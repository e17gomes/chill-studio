import re

def parts(job):
    lines = [s.strip() for s in job['script'].splitlines() if s.strip()]
    mode = job.get('mode','auto')
    turn = 0
    for line in lines:
        tag = re.match(r'^(a|b|n|narrador)\s*:\s*', line, re.I)
        role = tag[1].lower()[0] if tag else ''
        text = line[tag.end():] if tag else line
        if mode == 'narrator' or (mode == 'auto' and (role == 'n' or (not role and len(lines)==1))):
            yield 2, text, job.get('voiceN','pm_santa')
        else:
            speaker = {'a':0,'b':1}.get(role,turn)
            yield speaker, text, job.get('voiceB','pm_alex') if speaker else job.get('voiceA','pf_dora')
            turn = 1-speaker
