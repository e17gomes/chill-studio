import math, subprocess, wave, textwrap
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
import pythoncom, win32com.client

def narrate(txt,path):
    voice=win32com.client.Dispatch('SAPI.SpVoice')
    voice.Voice=voice.GetVoices("Language=416").Item(0)
    stream=win32com.client.Dispatch('SAPI.SpFileStream')
    stream.Open(str(path),3,False)
    voice.AudioOutputStream=stream
    voice.Speak(txt,16)
    stream.Close()
    with wave.open(str(path)) as w:
        return w.getnframes()/w.getframerate()

def render(p,title,lines,kids):
    state=p/'estado'
    pythoncom.CoInitialize()
    try:
        out=p/'saida/clips'
        out.mkdir(parents=True)
        face=ImageFont.truetype('C:/Windows/Fonts/arialbd.ttf',32)
        small=ImageFont.truetype('C:/Windows/Fonts/arialbd.ttf',19)
        dark='#1c1632'
        def scene(index,line):
            im=Image.new('RGB',(540,960))
            d=ImageDraw.Draw(im)
            for y in range(960):
                k=y/960
                a,b=((47,105,192),(177,239,236)) if kids else ((70,32,103),(255,155,123))
                d.line((0,y,540,y),tuple(int(i+(j-i)*k) for i,j in zip(a,b)))
            d.ellipse((300,200,490,390),'#ffe8af')
            for x in range(-20,560,65):
                h=380+(x*43)%164
                d.rectangle((x,h,x+61,700),'#434477' if kids else '#633a78')
                for yy in range(h+18,610,32):
                    d.rectangle((x+12,yy,x+23,yy+15),'#ffc281')
            d.rectangle((0,655,540,960),dark)
            d.text((270,115),'CLUBE DOS BLOCOS' if kids else 'NOVELA DA FEIRA',font=small,anchor='mm',fill='#fff5cb')
            d.multiline_text((270,180),textwrap.fill(title,22),font=face,fill='white',anchor='mm',align='center')
            return im
        chunks=[]
        for line in lines:
            chunks.extend(textwrap.wrap(line,width=56))
        parts=[]
        for i,line in enumerate(chunks):
            state.write_text(f'Cena {i+1} de {len(chunks)}')
            audio=p/f'{i}.wav'
            seconds=narrate(line,audio)
            background=scene(i,line)
            part=p/f'{i}.mp4'
            frames=math.ceil((seconds+.24)*24)
            with (p/'ffmpeg.log').open('ab') as err, subprocess.Popen(['ffmpeg','-v','error','-f','rawvideo','-pix_fmt','rgb24','-s','540x960','-r','24','-i','-','-i',str(audio),'-c:v','libx264','-preset','veryfast','-threads','3','-pix_fmt','yuv420p','-c:a','aac','-af','apad','-shortest',str(part)],stdin=subprocess.PIPE,stderr=err,creationflags=0x08000000) as proc:
                for frame in range(frames):
                    t=frame/24
                    im=background.copy()
                    d=ImageDraw.Draw(im)
                    for j,x in enumerate([155,385]):
                        active=i%2==j
                        y=int(516-(18*abs(math.sin(t*5)) if active else 0))
                        color=(['#5de6d0','#ff925e'] if kids else ['#ff5d58','#bbeb58'])[j]
                        d.ellipse((x-87,634,x+87,665),'#302443')
                        for sign in (-1,1):
                            d.line((x+sign*33,y+60,x+sign*41,638),dark,14)
                            d.rounded_rectangle((x+sign*41-24,627,x+sign*41+24,647),8,'white',dark,4)
                            hand=y+(int(math.sin(t*6)*34)-30 if active and sign==(1-2*j) else 56)
                            d.line((x+sign*70,y+14,x+sign*105,hand),dark,11)
                            d.ellipse((x+sign*105-12,hand-12,x+sign*105+12,hand+12),'white',dark,4)
                        box=(x-85,y-88,x+85,y+88)
                        if kids:
                            d.rounded_rectangle(box,18,color,dark,6)
                            d.rectangle((x-57,y-112,x+57,y-88),color,dark,5)
                        else:
                            d.ellipse(box,color,dark,6)
                            d.ellipse((x-6,y-118,x+58,y-83),'#45bd77',dark,4)
                        for sign in (-1,1):
                            u=x+sign*32
                            if (frame+13*j)%68<3: d.line((u-11,y-10,u+11,y-10),dark,6)
                            else:
                                d.ellipse((u-12,y-27,u+12,y+4),dark)
                                d.ellipse((u-6,y-23,u+2,y-15),'white')
                        if active and t<seconds: d.ellipse((x-18,y+19,x+18,y+25+int(abs(math.sin(t*14))*22)),dark)
                        else: d.arc((x-18,y+6,x+18,y+32),0,180,dark,5)
                    d.multiline_text((270,758),textwrap.fill(line,21),font=face,anchor='mm',align='center',fill='white',spacing=7)
                    d.rounded_rectangle((55,875,55+430*(i+(frame+1)/frames)/len(chunks),881),3,'#bcff68')
                    proc.stdin.write(im.tobytes())
                proc.stdin.close()
                if proc.wait(): raise RuntimeError('ffmpeg')
            parts.append("file '"+part.name+"'")
        (p/'partes.txt').write_text('\n'.join(parts))
        subprocess.run(['ffmpeg','-v','error','-f','concat','-safe','1','-i',str(p/'partes.txt'),'-c','copy','-movflags','+faststart',str(out/'episodio.mp4')],check=True,creationflags=0x08000000)
        state.write_text('Pronto')
    except Exception:
        import traceback
        (p/'log').write_text(traceback.format_exc(),encoding='utf8')
        state.write_text('Erro')
    finally:
        pythoncom.CoUninitialize()

