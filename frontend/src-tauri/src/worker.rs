use serde_json::Value;
use std::io::{BufReader,BufRead};
const CREATE_NO_WINDOW: u32 = 0x0800_0000;
struct Worker { used:std::time::Instant, child: Child, reader: BufReader<std::process::ChildStdout> }
struct Server(Mutex<Option<Worker>>);
fn start_worker() -> Result<Worker,String> {
    let base=std::env::current_exe().map_err(|e|e.to_string())?.with_file_name(".");
    let mut child=Command::new(base.join(".venv/Scripts/python.exe"))
        .args(["-u","desktop_worker.py"]).current_dir(&base)
        .env("PYTHONUTF8","1")
        .stdin(Stdio::piped()).stdout(Stdio::piped()).stderr(Stdio::null())
        .creation_flags(CREATE_NO_WINDOW).spawn().map_err(|e|e.to_string())?;
    let reader=BufReader::new(child.stdout.take().unwrap());
    Ok(Worker{child,reader,used:std::time::Instant::now()})
}

#[tauri::command]
async fn studio(app:AppHandle, mut payload:Value)->Result<Value,String>{
    let token=app.state::<Imports>().claim(&mut payload)?;
    let handle=app.clone();
    let result=tauri::async_runtime::spawn_blocking(move || -> Result<Value,String> {
        if payload["download"].as_bool()==Some(true){
            payload["destination"]=Value::String(app.path().download_dir().map_err(|e|e.to_string())?.to_string_lossy().into_owned());
        } else if let Some(obj)=payload.as_object_mut(){obj.remove("destination");}
        let state=app.state::<Server>();
        let mut slot=state.0.lock().map_err(|_|"Motor indisponível")?;
        if let Some(w)=slot.as_mut(){
            if w.child.try_wait().map_err(|e|e.to_string())?.is_some(){slot.take();}
        }
        if slot.is_none(){*slot=Some(start_worker()?);}
        let worker=slot.as_mut().unwrap();
        worker.used=std::time::Instant::now();
        writeln!(worker.child.stdin.as_mut().ok_or("Motor encerrado")?,"{}",payload).map_err(|e|e.to_string())?;
        let mut line=String::new();
        worker.reader.read_line(&mut line).map_err(|e|e.to_string())?;
        worker.used=std::time::Instant::now();
        let reply:Value=serde_json::from_str(&line).map_err(|_|"O motor local parou. Reinicie o Studio.")?;
        if let Some(path)=reply["media"].as_str(){
            app.asset_protocol_scope().allow_file(path).map_err(|e|e.to_string())?;
            return Ok(Value::String(path.to_owned()));
        }
        if let Some(err)=reply["error"].as_str(){return Err(err.to_owned());}
        Ok(reply["data"].clone())
    }).await.map_err(|e|e.to_string()).and_then(|reply|reply);
    // Success or failure, the staged copy is no longer needed.
    if let Some(id)=token {handle.state::<Imports>().cancel(&id);}
    result
}

fn idle_monitor(app:AppHandle){
    std::thread::spawn(move || loop {
        sleep(Duration::from_secs(15));
        if app.state::<Imports>().busy(){continue}
        let state=app.state::<Server>();
        let Ok(mut slot)=state.0.try_lock() else {continue};
        let Some(w)=slot.as_mut() else {continue};
        if w.used.elapsed()<Duration::from_secs(90){continue}
        let Some(pipe)=w.child.stdin.as_mut() else {continue};
        if pipe.write_all(b"{\"route\":\"idle\"}\n").is_err(){continue}
        let mut line=String::new();
        if w.reader.read_line(&mut line).is_ok() && line.trim()=="true" {
            drop(w.child.stdin.take());
            let _=w.child.wait();
            slot.take();
        }
    });
}
