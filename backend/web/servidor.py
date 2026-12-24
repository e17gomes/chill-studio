"""Serve the same Studio UI until the desktop process closes its input pipe."""
import sys
import threading

from waitress import create_server
from backend.studio import app, pool

def watch_stdin(stop):
    try:
        while sys.stdin.buffer.read(4096):
            pass
    finally:
        stop.set()

def main():
    server = create_server(app, host='127.0.0.1', port=8787,
                           max_request_body_size=app.config['MAX_CONTENT_LENGTH'])
    stop = threading.Event()
    threading.Thread(target=watch_stdin, args=(stop,), daemon=True).start()
    dispatcher = server.task_dispatcher
    try:
        while True:
            server.asyncore.loop(timeout=0.5, map=server._map, count=1)
            if stop.is_set():
                server.accepting = False
                with dispatcher.lock:
                    if not dispatcher.queue and not dispatcher.active_count:
                        break
    finally:
        server.close()
        dispatcher.shutdown(cancel_pending=False, timeout=3600)
        server.asyncore.close_all(server._map)
        pool.shutdown(wait=True)

if __name__ == '__main__':
    main()

