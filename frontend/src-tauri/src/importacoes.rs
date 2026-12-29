// Video staging owned by the desktop: the webview sends raw blocks and never chooses a path.
use serde_json::Value;
use std::{
    collections::{hash_map::RandomState, HashMap},
    fs::{self, File, OpenOptions},
    hash::{BuildHasher, Hasher},
    io::Write,
    path::{Path, PathBuf},
    sync::{Condvar, Mutex, MutexGuard},
    time::{Duration, Instant},
};
use tauri::{
    ipc::{InvokeBody, Request},
    State,
};

const STALE: Duration = Duration::from_secs(300);

#[link(name = "kernel32")]
extern "system" {
    fn SetThreadExecutionState(flags: u32) -> u32;
}

struct Item {
    file: Option<File>, // None once handed to the engine
    route: &'static str,
    name: String,
    size: u64,
    received: u64,
    touched: Instant,
}
type Items = HashMap<String, Item>;

pub struct Imports {
    dir: PathBuf,
    items: Mutex<Items>,
    changed: Condvar,
}

fn staging_dir(dir: &Path) -> bool {
    use std::os::windows::fs::MetadataExt;
    dir.symlink_metadata().is_ok_and(|meta| meta.is_dir() && meta.file_attributes() & 0x400 == 0)
}

impl Imports {
    pub fn new(dir: PathBuf) -> Self {
        // Never recursively delete a directory provided by the installation.
        // Only reap abandoned, app-named blocks older than a day.
        if staging_dir(&dir) {
            if let Ok(entries) = fs::read_dir(&dir) {
                for entry in entries.flatten() {
                    let name = entry.file_name();
                    let Some(name) = name.to_str() else { continue };
                    if name.len() != 32 || !name.bytes().all(|b| b.is_ascii_hexdigit() && !b.is_ascii_uppercase()) { continue }
                    let Ok(meta) = entry.path().symlink_metadata() else { continue };
                    if meta.is_file() && !meta.is_symlink() &&
                        meta.modified().ok().and_then(|m| m.elapsed().ok()).is_some_and(|age| age.as_secs() >= 86400) {
                        let _ = fs::remove_file(entry.path());
                    }
                }
            }
        }
        Imports { dir, items: Mutex::new(HashMap::new()), changed: Condvar::new() }
    }

    fn lock(&self) -> MutexGuard<'_, Items> {
        self.items.lock().unwrap_or_else(|e| e.into_inner())
    }

    fn start(&self, target: &str, size: u64, name: &str) -> Result<String, String> {
        let (route, limit, label, types): (&'static str, u64, &str, &[&str]) = match target {
            "cortes" => ("/criar", 3 << 30, "3 GB", &["mp4", "mov", "webm", "mkv"]),
            "diretor" => ("/api/diretor/clipe", 150 << 20, "150 MB", &["mp4"]),
            "narracao" => ("/api/diretor/narracao", 30 << 20, "30 MB", &["wav", "mp3"]),
            _ => return Err("Destino de importação inválido.".into()),
        };
        if size == 0 {
            return Err("O arquivo está vazio.".into());
        }
        if size > limit {
            return Err(format!("O limite é {label}."));
        }
        let ext = Path::new(name).extension().and_then(|e| e.to_str()).unwrap_or("").to_ascii_lowercase();
        if !types.contains(&ext.as_str()) {
            return Err("Formato de arquivo não aceito.".into());
        }
        fs::create_dir_all(&self.dir).map_err(|e| e.to_string())?;
        if !staging_dir(&self.dir) {return Err("Pasta de importação inválida.".into())}
        let random = || RandomState::new().build_hasher().finish();
        let id = format!("{:016x}{:016x}", random(), random());
        let file = OpenOptions::new()
            .write(true)
            .create_new(true)
            .open(self.dir.join(&id))
            .map_err(|e| e.to_string())?;
        let item = Item { file: Some(file), route, name: name.to_owned(), size, received: 0, touched: Instant::now() };
        self.lock().insert(id.clone(), item);
        self.changed.notify_all();
        Ok(id)
    }

    fn write(&self, id: &str, offset: u64, bytes: &[u8]) -> Result<(), String> {
        let mut items = self.lock();
        let item = items.get_mut(id).ok_or("Importação não autorizada ou expirada.")?;
        let file = item.file.as_mut().ok_or("Importação já enviada ao motor.")?;
        if offset != item.received {
            return Err("Bloco fora de ordem.".into());
        }
        if bytes.len() as u64 > item.size - item.received {
            return Err("O arquivo excede o tamanho informado.".into());
        }
        if let Err(e) = file.write_all(bytes) {
            self.discard(&mut items, id);
            return Err(format!("Não foi possível gravar o vídeo: {e}"));
        }
        item.received += bytes.len() as u64;
        item.touched = Instant::now();
        Ok(())
    }

    fn discard(&self, items: &mut Items, id: &str) {
        if items.remove(id).is_some() && staging_dir(&self.dir) {
            let _ = fs::remove_file(self.dir.join(id));
        }
        self.changed.notify_all();
    }

    pub fn cancel(&self, id: &str) {
        self.discard(&mut self.lock(), id);
    }

    // Strips anything the webview claims about files; only a complete import for this route goes through.
    pub fn claim(&self, payload: &mut Value) -> Result<Option<String>, String> {
        let Some(obj) = payload.as_object_mut() else { return Err("Pedido inválido.".into()) };
        obj.remove("filename");
        let token = obj.remove("token");
        let route = obj.get("route").and_then(Value::as_str).unwrap_or("").to_owned();
        if route == "chunk" || route == "cancel" {
            return Err("Pedido inválido.".into());
        }
        let Some(Value::String(id)) = token else { return Ok(None) };
        if !obj.contains_key("form") {
            return Ok(None);
        }
        let mut items = self.lock();
        let Some(item) = items.get_mut(&id) else { return Ok(None) };
        if item.file.is_none() || item.received != item.size || item.route != route {
            return Ok(None);
        }
        item.file = None;
        obj.insert("token".into(), Value::String(id.clone()));
        obj.insert("filename".into(), Value::String(item.name.clone()));
        Ok(Some(id))
    }

    pub fn busy(&self) -> bool {
        !self.lock().is_empty()
    }

    // Transfers that stopped arriving (webview gone) are dropped; submitted ones belong to `studio`.
    fn expire(&self, items: &mut Items, now: Instant) {
        let old: Vec<String> = items
            .iter()
            .filter(|(_, i)| i.file.is_some() && now.saturating_duration_since(i.touched) >= STALE)
            .map(|(id, _)| id.clone())
            .collect();
        for id in old {
            self.discard(items, &id);
        }
    }

    // Runs on its own thread because the execution state is per thread.
    pub fn watch(&self) {
        let mut awake = false;
        let mut items = self.lock();
        loop {
            self.expire(&mut items, Instant::now());
            if items.is_empty() == awake {
                awake = !awake;
                // ES_CONTINUOUS, plus ES_SYSTEM_REQUIRED while transferring.
                unsafe { SetThreadExecutionState(if awake { 0x8000_0001 } else { 0x8000_0000 }) };
            }
            items = if awake {
                self.changed.wait_timeout(items, Duration::from_secs(15)).unwrap_or_else(|e| e.into_inner()).0
            } else {
                self.changed.wait(items).unwrap_or_else(|e| e.into_inner())
            };
        }
    }
}

#[tauri::command]
pub fn iniciar(imports: State<'_, Imports>, destino: String, tamanho: u64, nome: String) -> Result<String, String> {
    imports.start(&destino, tamanho, &nome)
}

#[tauri::command]
pub async fn bloco(request: Request<'_>, imports: State<'_, Imports>) -> Result<(), String> {
    let header = |name: &str| request.headers().get(name).and_then(|v| v.to_str().ok());
    let id = header("x-id").ok_or("Bloco sem identificação.")?;
    let offset: u64 = header("x-offset").and_then(|v| v.parse().ok()).ok_or("Bloco sem posição.")?;
    let InvokeBody::Raw(bytes) = request.body() else { return Err("O bloco precisa ser binário.".into()) };
    imports.write(id, offset, bytes)
}

#[tauri::command]
pub fn cancelar(imports: State<'_, Imports>, id: String) {
    imports.cancel(&id);
}

#[cfg(test)]
mod tests {
    use super::*;
    use serde_json::json;

    fn imports(name: &str) -> Imports {
        Imports::new(std::env::temp_dir().join(format!("chill-{}-{name}", std::process::id())))
    }
    fn send(i: &Imports, id: &str, route: &str) -> (Option<String>, Value) {
        let mut payload = json!({"route": route, "form": {}, "token": id, "filename": "../x.mp4"});
        (i.claim(&mut payload).unwrap(), payload)
    }

    #[test]
    fn keeps_unrelated_files_on_startup() {
        let dir = imports("preserve").dir;
        fs::create_dir_all(&dir).unwrap();
        let own = dir.join("anotacoes.txt");
        fs::write(&own, b"preservar").unwrap();
        let _ = Imports::new(dir.clone());
        assert_eq!(fs::read(&own).unwrap(), b"preservar");
        fs::remove_file(own).unwrap();
        let _ = fs::remove_dir(dir);
    }

    #[test]
    fn offset_incomplete_and_excess() {
        let i = imports("blocos");
        let id = i.start("cortes", 6, "ação.MP4").unwrap();
        assert!(i.write(&id, 1, b"abc").is_err());
        i.write(&id, 0, b"abc").unwrap();
        assert!(i.write(&id, 0, b"abc").is_err());
        assert!(send(&i, &id, "/criar").0.is_none()); // incomplete
        assert!(i.write(&id, 3, b"defg").is_err());
        i.write(&id, 3, b"def").unwrap();
        assert!(send(&i, &id, "/api/diretor/clipe").1.get("token").is_none());
        let (claimed, payload) = send(&i, &id, "/criar");
        assert_eq!(claimed, Some(id.clone()));
        assert_eq!(payload["filename"], "ação.MP4");
        assert!(send(&i, &id, "/criar").0.is_none()); // single use
        assert_eq!(fs::read(i.dir.join(&id)).unwrap(), b"abcdef");
        i.cancel(&id);
        assert!(!i.dir.join(&id).exists() && !i.busy());
    }

    #[test]
    fn limits_cancel_and_expiry() {
        let i = imports("limites");
        assert!(i.start("cortes", (3 << 30) + 1, "a.mp4").is_err());
        assert!(i.start("diretor", (150 << 20) + 1, "a.mp4").is_err());
        assert!(i.start("diretor", 1, "a.mov").is_err());
        assert!(i.start("narracao", (30 << 20) + 1, "a.wav").is_err());
        assert!(i.start("narracao", 1, "a.mp4").is_err());
        assert!(i.start("outro", 1, "a.mp4").is_err());
        assert!(i.claim(&mut json!({"route": "chunk"})).is_err());
        let id = i.start("diretor", 4, "a.mp4").unwrap();
        i.cancel(&id);
        assert!(!i.dir.join(&id).exists() && i.write(&id, 0, b"a").is_err());
        let id = i.start("cortes", 4, "a.mp4").unwrap();
        i.expire(&mut i.lock(), Instant::now() + STALE);
        assert!(!i.dir.join(&id).exists() && !i.busy());
    }
}
