"""Roda no ambiente Python do Clipsmith: `render <pasta>` refaz um corte; `rostos <imagens>` detecta rostos, uma linha por imagem."""
import json
import shutil
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]/'clipsmith/scripts'))
import clipper_cli
import setup_env

def render(job):
    from clipper.config import load_config
    from clipper.diarize import load_transcript
    from clipper.render import render_clips
    from clipper.transcribe import all_words
    saida=job.parents[1]/'saida'
    moment=json.loads((job/'input.json').read_text(encoding='utf8'))
    meta=json.loads((saida/'meta.json').read_text(encoding='utf8'))
    meta['video']=str((saida/meta['video']).resolve())
    cfg=load_config(Path.cwd(),campaign=meta.get('campaign'))
    if (saida/'signals.json').exists():shutil.copyfile(saida/'signals.json',job/'signals.json')
    render_clips(meta,[moment],all_words(load_transcript(saida)),job,cfg,force=True)

def faces(image):
    """Caixas [x,y,w,h] em pixels da imagem. Nunca baixa o modelo: sem YuNet local, usa o Haar do OpenCV."""
    import cv2
    import numpy as np
    from clipper.faces import FACE_MODEL, Detector
    from clipper.signals import _data_dir
    img=cv2.imdecode(np.fromfile(image,np.uint8),cv2.IMREAD_COLOR)
    scale=640/img.shape[1]
    small=cv2.resize(img,(640,int(img.shape[0]*scale)))
    if hasattr(cv2,'FaceDetectorYN') and (_data_dir()/'models'/FACE_MODEL['file']).is_file():
        boxes=[d['box'] for d in Detector()(small)]
    else:
        cascade=cv2.CascadeClassifier(cv2.data.haarcascades+'haarcascade_frontalface_default.xml')
        boxes=cascade.detectMultiScale(cv2.cvtColor(small,cv2.COLOR_BGR2GRAY),1.15,6,minSize=(50,50))
    print(json.dumps([[float(v)/scale for v in b] for b in boxes]))

def every(images):
    for image in images:faces(image)

def main(args):
    if not clipper_cli.in_venv():
        python=setup_env.venv_python()
        if not python.exists():sys.exit('O motor de cortes não está instalado. Abra Ajustes.')
        return subprocess.call([str(python),__file__,*args])
    {'render':lambda x:render(x[0]),'rostos':every}[args[0]]([Path(x) for x in args[1:]])
    return 0

if __name__=='__main__':sys.exit(main(sys.argv[1:]))
