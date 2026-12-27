"""Mede tempo e pico de memória do render na CPU com o enquadramento Entrevista ligado e desligado.

    python scripts/medir_entrevista.py video.mp4 [--segundos 60]

"Desligado" é o modo face. A transcrição é feita uma vez e fica fora da medição.
"""
import argparse, json, os, subprocess, sys, tempfile, time
from pathlib import Path

CLI = Path(__file__).resolve().parents[1] / 'clipsmith/scripts/clipper_cli.py'

# POSIX: um processo intermediário por medição, porque ru_maxrss de filhos só acumula.
POSIX = ('import resource,subprocess,sys;c=subprocess.call(sys.argv[2:]);'
         'open(sys.argv[1],"w").write(str(resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss));sys.exit(c)')


def windows(cmd, cwd, env):
    """Pico de memória confirmada de toda a árvore (Python + ffmpeg), via Job Object."""
    import ctypes
    from ctypes import wintypes

    class Basic(ctypes.Structure):
        _fields_ = [('a', ctypes.c_int64), ('b', ctypes.c_int64), ('flags', wintypes.DWORD),
                    ('c', ctypes.c_size_t), ('d', ctypes.c_size_t), ('e', wintypes.DWORD),
                    ('f', ctypes.c_size_t), ('g', wintypes.DWORD), ('h', wintypes.DWORD)]

    class Extended(ctypes.Structure):
        _fields_ = [('basic', Basic), ('io', ctypes.c_uint64 * 6), ('process', ctypes.c_size_t),
                    ('job', ctypes.c_size_t), ('peak_process', ctypes.c_size_t), ('peak_job', ctypes.c_size_t)]

    k = ctypes.WinDLL('kernel32', use_last_error=True)
    k.CreateJobObjectW.restype = wintypes.HANDLE
    k.AssignProcessToJobObject.argtypes = [wintypes.HANDLE, wintypes.HANDLE]
    k.QueryInformationJobObject.argtypes = [wintypes.HANDLE, ctypes.c_int, ctypes.c_void_p, wintypes.DWORD,
                                            ctypes.c_void_p]
    k.CloseHandle.argtypes = [wintypes.HANDLE]
    job = k.CreateJobObjectW(None, None)
    process = subprocess.Popen(cmd, cwd=cwd, env=env)
    try:
        if not k.AssignProcessToJobObject(job, int(process._handle)):
            raise ctypes.WinError(ctypes.get_last_error())
        code = process.wait()
        info = Extended()
        if not k.QueryInformationJobObject(job, 9, ctypes.byref(info), ctypes.sizeof(info), None):
            raise ctypes.WinError(ctypes.get_last_error())
        return code, info.peak_job
    finally:
        process.kill()
        k.CloseHandle(job)


def measure(cmd, cwd, env):
    start = time.perf_counter()
    if os.name == 'nt':
        code, peak = windows(cmd, cwd, env)
    else:
        out = Path(cwd) / 'peak'
        code = subprocess.call([sys.executable, '-c', POSIX, str(out), *cmd], cwd=cwd, env=env)
        peak = int(out.read_text()) * (1 if sys.platform == 'darwin' else 1024)
    if code:
        sys.exit(f'O render falhou (código {code}).')
    return time.perf_counter() - start, peak


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument('video', type=Path)
    ap.add_argument('--segundos', type=int, default=60)
    a = ap.parse_args()
    video = a.video.resolve(strict=True)
    env = dict(os.environ, PYTHONUTF8='1')
    with tempfile.TemporaryDirectory(prefix='medir-') as tmp:
        folder = Path(tmp) / 'saida'
        cfg = {'performance': 'lite', 'chill_exact': True, 'min_seconds': 2, 'max_seconds': max(180, a.segundos),
               'variation': {'enabled': False}, 'video': {'encoder': 'libx264', 'preset': 'superfast'}}

        def config(mode):
            (Path(tmp) / 'clipper.yaml').write_text(json.dumps(dict(cfg, reframe=mode)), encoding='utf-8')

        config('face')
        cli = [sys.executable, str(CLI)]
        subprocess.run([*cli, 'prepare', str(video), '--out', str(folder), '--model', 'base',
                        '--end', str(a.segundos)], cwd=tmp, env=env, check=True)
        window = json.loads((folder / 'meta.json').read_text(encoding='utf-8'))['window']
        (folder / 'moments.json').write_text(json.dumps(
            [{'start': window[0], 'end': window[1], 'title': 'medicao'}]), encoding='utf-8')
        results = []
        for label, mode in (('desligado (face)', 'face'), ('ligado (entrevista)', 'interview')):
            config(mode)
            seconds, peak = measure([*cli, 'render', str(folder), '--force', '--no-qa'], tmp, env)
            results.append(f'{label}: {seconds:.1f} s, pico {peak / 1024 ** 2:.0f} MB')
        kind = 'memória confirmada da árvore de processos' if os.name == 'nt' else 'RSS do maior processo'
        print(f'\nTrecho de {window[1] - window[0]:.0f} s · {kind}', *results, sep='\n')


if __name__ == '__main__':
    main()
