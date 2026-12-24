import webbrowser, socket, threading
from backend.studio import app, serve, host
url='http://'+host+'/'
with socket.socket() as s:
    running=s.connect_ex(('127.0.0.1',8787))==0
if running:
    webbrowser.open(url)
else:
    print('Chill Studio - mantenha esta janela aberta. '+url)
    threading.Timer(1,webbrowser.open,args=[url]).start()
    serve(app,host='127.0.0.1',port=8787,max_request_body_size=3*1024**3)
