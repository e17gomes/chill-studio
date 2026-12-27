"""Compara a rota base64 (modo de testes) com a leitura por token, usando a mesma entrada.

Uso: python scripts/medir_importacao.py [video] [--mib 256]

Simula em um único processo o trabalho de codificar, transportar em JSON e gravar.
Não mede: WebView2/FileReader, IPC do Tauri, o código Rust, o pipe stdin, o Flask,
a memória nativa (só o heap do Python) nem o efeito do antivírus. No caminho por
token, a gravação dos blocos é feita em Python no lugar do Rust.
"""
import argparse, base64, filecmp, json, os, shutil, tempfile, time, tracemalloc
from pathlib import Path

STEP = 1024 * 1024

def blocks(source):
    with source.open('rb') as f:
        while block := f.read(STEP):
            yield block

def via_base64(source, folder):
    staged, final = folder / 'temporario', folder / 'base64.mp4'
    for block in blocks(source):
        line = json.dumps({'route': 'chunk', 'chunk': base64.b64encode(block).decode()})
        with staged.open('ab') as f:
            f.write(base64.b64decode(json.loads(line)['chunk'], validate=True))
    shutil.copyfile(staged, final)  # o antigo f.save duplicava o temporário
    staged.unlink()
    return final

def via_token(source, folder):
    staged, final = folder / 'importacao', folder / 'token.mp4'
    with staged.open('xb') as f:
        for block in blocks(source):
            f.write(block)
    shutil.move(staged, final)
    return final

def measure(route, source, folder):
    start = time.perf_counter()
    result = route(source, folder)
    seconds = time.perf_counter() - start
    assert filecmp.cmp(source, result, shallow=False), 'conteúdo diferente da origem'
    result.unlink()
    tracemalloc.start()  # passada separada: o rastreamento distorce o tempo
    route(source, folder).unlink()
    peak = tracemalloc.get_traced_memory()[1]
    tracemalloc.stop()
    return seconds, peak

def main():
    args = argparse.ArgumentParser(description=__doc__)
    args.add_argument('video', nargs='?', type=Path)
    args.add_argument('--mib', type=int, default=256, help='tamanho da entrada gerada sem vídeo')
    args = args.parse_args()
    with tempfile.TemporaryDirectory(prefix='chill-medir-') as temp:
        folder = Path(temp)
        source = args.video
        if not source:
            source = folder / 'entrada.mp4'
            with source.open('wb') as f:
                for _ in range(args.mib):
                    f.write(os.urandom(STEP))
        print(f'Entrada: {source.stat().st_size / STEP:.1f} MiB')
        for name, route in (('base64', via_base64), ('token', via_token)):
            seconds, peak = measure(route, source, folder)
            print(f'{name:7} {seconds:8.2f} s   pico Python {peak / STEP:6.2f} MiB')

if __name__ == '__main__':
    main()
