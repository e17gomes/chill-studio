"""Converte apenas as opções aceitas pelo editor em parâmetros do Clipsmith."""
import re

def options(form):
    def pick(key,default,*values):
        v=form.get(key,default)
        if v not in (default,*values):raise ValueError('Opção de corte inválida.')
        return v
    def number(key,default,lo,hi):
        v=int(form.get(key,default))
        if not lo<=v<=hi:raise ValueError('Valor fora do intervalo.')
        return v
    def color(key,default):
        v=form.get(key,default)
        if not re.fullmatch('#[0-9a-fA-F]{6}',v):raise ValueError('Cor inválida.')
        return v
    def toggle(key,default=True):
        return pick(key,'true' if default else 'false','true','false')=='true'
    def time(key):
        raw=form.get(key,'').strip()
        if not raw:return None
        if not re.fullmatch(r'\d{1,5}(?::[0-5]\d){0,2}',raw):raise ValueError('Use segundos, mm:ss ou hh:mm:ss.')
        result=0
        for part in raw.split(':'):result=result*60+int(part)
        return result
    start,end=time('start'),time('end')
    manual=pick('mode','auto','manual')=='manual'
    if end is not None and end<=(start or 0):raise ValueError('O fim precisa ser posterior ao início.')
    if manual and (end is None or not 2<=end-(start or 0)<=180):
        raise ValueError('Defina um trecho de 2 a 180 segundos.')
    if not manual and end and end-(start or 0)<int(form.get('lo',20)):
        raise ValueError('O trecho é menor que a duração mínima.')
    cfg={
        'performance':'lite','whisper_threads':4,
        'filtro_pt':pick('filtro','mute','mask','off'),
        'aspect':pick('aspect','9:16','4:5','1:1'),
        'reframe':pick('frame','face','blur','split','interview'),
        'zoom_punch':'auto' if toggle('zoom',False) else 'off',
        'variation':{'enabled':False},
        'tighten':{'enabled':not manual and toggle('tighten'),'max_pause':number('pause',45,20,150)/100},
        'captions':{
            'burn':pick('style','green','off')!='off',
            'preset':pick('preset','bold','minimal','boxed'),
            'font':pick('font','Arial','Verdana','Impact','Georgia'),
            'font_size':number('size',82,40,110),
            'position_y':number('position',58,15,82)/100,
            'words_per_line':number('words',3,1,6),
            'outline':number('outline',7,0,12),
            'color':color('color','#FFFFFF'),'highlight_color':color('accent','#72FF26'),
            'karaoke':toggle('karaoke'),'uppercase':toggle('upper')},
        'video':{'encoder':'libx264','preset':'superfast','normalize_audio':toggle('normalize')},
    }
    if toggle('revisar',False) and not manual:cfg['chill_review']=True
    if cfg['reframe']=='split':
        cfg['split']={'facecam_box':[.75 if pick('camera','left','right')=='right' else 0,0,.25,.3],
                      'facecam_share':number('share',35,25,55)/100}
    return cfg,start,end,manual
