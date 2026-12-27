// The only job monitor: reads local files, never wakes Python or sends media to the webview.
use serde_json::json;
use std::{
    collections::HashMap,
    fs,
    io::{Read, Seek, SeekFrom},
    path::{Path, PathBuf},
    thread::sleep,
    time::Duration,
};
use tauri::{AppHandle, Emitter};
use tauri_plugin_notification::NotificationExt;

const TAIL: u64 = 8 * 1024;

#[derive(Clone, PartialEq)]
struct Job {
    state: String,
    msg: String,
}
type Jobs = HashMap<String, Job>;

// Same list as `finished` in useProjects.ts.
fn active(state: &str) -> bool {
    !matches!(state, "Pronto" | "Erro" | "Sem cortes" | "Interrompido" | "Aguardando revisão")
}

fn notice(state: &str) -> Option<&'static str> {
    match state {
        "Pronto" => Some("Projeto pronto na biblioteca."),
        "Erro" => Some("Erro ao processar. Confira o projeto na biblioteca."),
        "Sem cortes" => Some("Processamento concluído sem cortes."),
        "Aguardando revisão" => Some("Trechos prontos para revisar."),
        _ => None,
    }
}

// Last non-blank line (its last 200 characters, like /lista), reading at most TAIL bytes.
fn last_line(path: &Path) -> String {
    let Ok(mut file) = fs::File::open(path) else { return String::new() };
    let len = file.metadata().map(|m| m.len()).unwrap_or(0);
    let mut bytes = Vec::new();
    if file.seek(SeekFrom::Start(len.saturating_sub(TAIL))).is_err() || file.take(TAIL).read_to_end(&mut bytes).is_err() {
        return String::new();
    }
    let text = String::from_utf8_lossy(&bytes);
    let line = text.rsplit(['\n', '\r']).map(str::trim_end).find(|l| !l.is_empty()).unwrap_or("");
    line.chars().skip(line.chars().count().saturating_sub(200)).collect()
}

fn scan(dir: &Path, previous: &Jobs) -> Option<Jobs> {
    let entries = fs::read_dir(dir).ok()?;
    Some(
        entries
            .flatten()
            .filter_map(|entry| {
                let path = entry.path();
                let id = entry.file_name().to_string_lossy().into_owned();
                let state = String::from_utf8_lossy(&fs::read(path.join("estado")).ok()?).trim().to_owned();
                // Empty means Python is rewriting it: keep what we knew.
                if state.is_empty() {
                    let old = previous.get(&id)?.clone();
                    return Some((id, old));
                }
                Some((id, Job { state, msg: last_line(&path.join("log")) }))
            })
            .collect(),
    )
}

// (id, job, notification) for what differs since the previous pass.
fn changes<'a>(previous: &Jobs, current: &'a Jobs) -> Vec<(&'a str, &'a Job, Option<&'static str>)> {
    current
        .iter()
        .filter_map(|(id, job)| {
            let old = previous.get(id);
            if old == Some(job) {
                return None;
            }
            let note = match old {
                Some(old) if old.state != job.state => notice(&job.state),
                _ => None,
            };
            Some((id.as_str(), job, note))
        })
        .collect()
}

pub fn watch_jobs(app: AppHandle, jobs: PathBuf) {
    std::thread::spawn(move || {
        let mut previous = scan(&jobs, &Jobs::new()).unwrap_or_default();
        loop {
            let busy = previous.values().any(|job| active(&job.state));
            sleep(Duration::from_secs(if busy { 1 } else { 6 }));
            let Some(current) = scan(&jobs, &previous) else { continue };
            for (id, job, note) in changes(&previous, &current) {
                let _ = app.emit("projeto", json!({"id": id, "estado": job.state, "msg": job.msg}));
                if let Some(body) = note {
                    let _ = app.notification().builder().title("Chill Studio").body(body).show();
                }
            }
            previous = current;
        }
    });
}

#[cfg(test)]
mod tests {
    use super::*;

    fn folder(name: &str) -> PathBuf {
        let dir = std::env::temp_dir().join(format!("chill-{}-{name}", std::process::id()));
        let _ = fs::remove_dir_all(&dir);
        fs::create_dir_all(&dir).unwrap();
        dir
    }

    #[test]
    fn large_and_missing_log() {
        let dir = folder("log");
        assert_eq!(last_line(&dir.join("log")), "");
        let text = "linha\n".repeat(100_000) + &"ç".repeat(10_000) + "fim\r\n\n";
        fs::write(dir.join("log"), text).unwrap();
        let line = last_line(&dir.join("log"));
        assert_eq!(line.chars().count(), 200);
        assert!(line.ends_with("çfim"));
    }

    #[test]
    fn two_projects_change_independently() {
        let dir = folder("jobs");
        for id in ["a", "b"] {
            fs::create_dir(dir.join(id)).unwrap();
            fs::write(dir.join(id).join("estado"), "Processando").unwrap();
        }
        let first = scan(&dir, &Jobs::new()).unwrap();
        assert!(changes(&first, &first).is_empty());
        fs::write(dir.join("a/estado"), "Aguardando revisão").unwrap();
        fs::write(dir.join("b/log"), "PROGRESS render 40%").unwrap();
        let second = scan(&dir, &first).unwrap();
        let mut found = changes(&first, &second);
        found.sort_by_key(|c| c.0);
        assert_eq!(found.len(), 2);
        assert_eq!(found[0].2, Some("Trechos prontos para revisar."));
        assert_eq!((found[1].1.msg.as_str(), found[1].2), ("PROGRESS render 40%", None));
        fs::write(dir.join("b/estado"), "").unwrap();
        assert!(changes(&second, &scan(&dir, &second).unwrap()).is_empty());
    }
}
