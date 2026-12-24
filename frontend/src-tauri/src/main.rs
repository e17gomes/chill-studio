#![cfg_attr(not(debug_assertions), windows_subsystem = "windows")]

use std::{
    collections::HashMap,
    fs,
    io::Write,
    
    os::windows::process::CommandExt,
    path::PathBuf,
    process::{Child, Command, Stdio},
    sync::Mutex,
    thread::sleep,
    time::{Duration},
};
use tauri::{
    menu::{Menu, MenuItem},
    tray::{MouseButton, MouseButtonState, TrayIconBuilder, TrayIconEvent},
    webview::NewWindowResponse,
    AppHandle, Manager, RunEvent, Url, WebviewUrl, WebviewWindowBuilder, WindowEvent,
};
use tauri_plugin_notification::NotificationExt;
use tauri_plugin_opener::OpenerExt;

include!("worker.rs");
fn show(app: &AppHandle) {
    if let Some(w) = app.get_webview_window("main") {
        let _ = w.unminimize();
        let _ = w.show();
        let _ = w.set_focus();
    }
}

fn external(app: &AppHandle, url: &Url) {
    if url.scheme() == "https" {
        let _ = app.opener().open_url(url.as_str(), None::<&str>);
    }
}

fn is_local(url: &Url) -> bool {
    url.scheme()=="http" && url.host_str()==Some("tauri.localhost") && url.port().is_none()
}

// Observe local job status without polling the API or sending media to the webview.
fn watch_jobs(app: AppHandle, jobs: PathBuf) {
    std::thread::spawn(move || {
        let mut previous = HashMap::new();
        loop {
            let mut current = HashMap::new();
            if let Ok(entries) = fs::read_dir(&jobs) {
                for entry in entries.flatten() {
                    let path = entry.path();
                    let Ok(state) = fs::read_to_string(path.join("estado")) else {
                        continue;
                    };
                    if state.is_empty() {
                        continue;
                    }
                    let finished = matches!(state.as_str(), "Pronto" | "Erro" | "Sem cortes");
                    if finished && previous.get(&path).copied() == Some(false) {
                        let body = match state.as_str() {
                            "Pronto" => "Projeto pronto na biblioteca.",
                            "Erro" => "Erro ao processar. Confira o projeto na biblioteca.",
                            _ => "Processamento concluído sem cortes.",
                        };
                        let _ = app
                            .notification()
                            .builder()
                            .title("Chill Studio")
                            .body(body)
                            .show();
                    }
                    current.insert(path, finished);
                }
                previous = current;
            }
            sleep(Duration::from_secs(6));
        }
    });
}

fn main() {
    tauri::Builder::default()
        .plugin(tauri_plugin_single_instance::init(|app, _args, _cwd| show(app)))
        .plugin(tauri_plugin_notification::init())
        .plugin(tauri_plugin_opener::Builder::new().open_js_links_on_click(false).build())
        .invoke_handler(tauri::generate_handler![studio])
        .setup(|app| {
            let handle = app.handle().clone();
            app.manage(Server(Mutex::new(None)));
            idle_monitor(handle.clone());
            let (nav, new_win) = (handle.clone(), handle.clone());
            let test = std::env::args().any(|arg| arg == "--self-test");
            let mut builder = WebviewWindowBuilder::new(app, "main", WebviewUrl::App("index.html".into()))
                .title("Chill Studio")
                .inner_size(1280.0, 850.0)
                .min_inner_size(420.0, 420.0)
                .initialization_script("if (location.origin === 'http://tauri.localhost') window.__CHILL_DESKTOP__ = true;")
                .center()
                .visible(!test)
                .disable_drag_drop_handler()
                .on_navigation(move |u| {
                    if is_local(u) {
                        true
                    } else {
                        external(&nav, u);
                        false
                    }
                })
                .on_new_window(move |u, _| {
                    external(&new_win, &u);
                    NewWindowResponse::Deny
                });
            if test {
                // Test the installed WebView2 and the actual React bundle without changing projects.
                builder = builder.initialization_script(r#"
                  window.addEventListener("DOMContentLoaded", () => {
                    const routes = ["/","/criacoes","/agenda","/contas","/lixeira"];
                    const timer = setInterval(() => {
                      if (document.querySelector(".windowControls") && document.querySelector("main h1") && document.querySelector("nav") &&
                          routes.every(path => document.querySelector('nav a[href="' + path + '"]'))) {
                        clearInterval(timer);
                        Promise.all(["/lista","/api/agenda","/api/diretor","/api/lixeira"].map(route=>window.__TAURI_INTERNALS__.invoke("studio",{payload:{route}}))).then(([projects,agenda])=>{
                          if(Array.isArray(projects)&&Array.isArray(agenda.items)) document.title = "ChillStudioSelfTestOK";
                        });
                      }
                    }, 150);
                  });
                "#).on_document_title_changed(|win,title| {
                    if title == "ChillStudioSelfTestOK" { win.app_handle().exit(0); }
                });
                let timeout = handle.clone();
                std::thread::spawn(move || {sleep(Duration::from_secs(40)); timeout.exit(3);});
            }
            let main_window = builder.build()?;
            if !test {
                if let Ok(Some(monitor)) = main_window.current_monitor() {
                    let screen = monitor.size().to_logical::<f64>(monitor.scale_factor());
                    main_window.set_size(tauri::LogicalSize::new(
                        1280.0_f64.min(screen.width * 0.94),
                        850.0_f64.min(screen.height * 0.86),
                    ))?;
                    main_window.center()?;
                }
                watch_jobs(handle.clone(),std::env::current_exe()?.with_file_name("projetos"));
            }

            let show_i = MenuItem::with_id(app, "show", "Mostrar", true, None::<&str>)?;
            let quit_i = MenuItem::with_id(app, "quit", "Sair", true, None::<&str>)?;
            let menu = Menu::with_items(app, &[&show_i, &quit_i])?;
            TrayIconBuilder::new()
                .icon(app.default_window_icon().cloned().ok_or("ícone padrão ausente")?)
                .tooltip("Chill Studio")
                .menu(&menu)
                .show_menu_on_left_click(false)
                .on_menu_event(|app, event| match event.id().as_ref() {
                    "show" => show(app),
                    "quit" => app.exit(0),
                    _ => {}
                })
                .on_tray_icon_event(|tray, event| {
                    if let TrayIconEvent::Click {
                        button: MouseButton::Left,
                        button_state: MouseButtonState::Up,
                        ..
                    } = event
                    {
                        show(tray.app_handle());
                    }
                })
                .build(app)?;
            Ok(())
        })
        .on_window_event(|window, event| {
            if let WindowEvent::CloseRequested { api, .. } = event {
                api.prevent_close();
                let _ = window.hide();
            }
        })
        .build(tauri::generate_context!())
        .expect("erro ao iniciar o Chill Studio")
        .run(|app, event| {
            if let RunEvent::Exit = event {
                let server = app.state::<Server>();
                if let Ok(mut guard) = server.0.lock() {
                    drop(guard.take());
                };
            }
        });
}
