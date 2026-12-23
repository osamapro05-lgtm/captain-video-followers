"""Captain Video Followers: one script, called by Claude from the person's own folder (Videos, Output and work live there).  python run.py <command>
  setup                      install everything once (private folder: ~/.captain-edit)
  new <video> [name] [lang]  frames, contact sheet, transcript with word times, sound of the opening
  cutout <name>              cut the speaker out of the kept frames (needs work/<name>/edit.json)
  preview <name> 0.5,2,4     stills at those seconds of the edited video -> work/<name>/preview.jpg
  render <name>              the final edit -> Output/, then checks it
  styles                     the styles that are here
  selftest                   checks the time maths"""
import sys, os, json, re, shutil, subprocess, urllib.request
from pathlib import Path
ENG = Path(__file__).resolve().parent; ROOT = Path.cwd(); STY = ENG.parent/'styles'; HOME = Path.home()/'.captain-edit'; VENV = HOME/'venv'
PY = VENV/('Scripts/python.exe' if os.name == 'nt' else 'bin/python')
PKGS = ['numpy', 'pillow', 'onnxruntime', 'faster-whisper', 'imageio-ffmpeg', 'playwright']
RVM = HOME/'rvm_mobilenetv3_fp32.onnx'
RVM_URL = 'https://github.com/PeterL1n/RobustVideoMatting/releases/download/v1.0.0/rvm_mobilenetv3_fp32.onnx'
os.environ.setdefault('HF_HUB_DISABLE_SYMLINKS_WARNING', '1')
FPS, SR, W, H = 30, 48000, 1080, 1920
for s in (sys.stdout, sys.stderr): s.reconfigure(encoding='utf-8')
die = lambda m: sys.exit('STOP: ' + m)

# ---------- setup ----------
def setup():
    for n in ('Videos', 'Output'): (ROOT/n).mkdir(exist_ok=True)
    if sys.version_info < (3, 10): die('Python 3.10 or newer is needed')
    HOME.mkdir(exist_ok=True)
    if not PY.exists(): subprocess.run([sys.executable, '-m', 'venv', str(VENV)], check=True)
    subprocess.run([str(PY), '-m', 'pip', 'install', '-q', '--disable-pip-version-check', *PKGS], check=True)
    if not RVM.exists():
        tmp = RVM.with_suffix('.part'); urllib.request.urlretrieve(RVM_URL, tmp); tmp.replace(RVM)
    subprocess.run([str(PY), __file__, '_warm'], check=True)
def warm():
    import asyncio; from playwright.async_api import async_playwright
    async def go():
        async with async_playwright() as p:
            try: b = await browser(p)
            except Exception:
                subprocess.run([sys.executable, '-m', 'playwright', 'install', 'chromium'], check=True); b = await browser(p)
            await b.close()
    asyncio.run(go()); whisper(); ff('-version'); print('READY')

# ---------- styles ----------
def style_names(): return sorted(p.parent.name for p in STY.glob('*/STYLE.md'))
def styles():
    for n in style_names(): print(f'{n}: ' + (STY/n/'STYLE.md').read_text(encoding='utf8').splitlines()[0].lstrip('# '))

# ---------- helpers ----------
def ff(*a, **k):
    import imageio_ffmpeg
    r = subprocess.run([imageio_ffmpeg.get_ffmpeg_exe(), '-hide_banner', '-nostdin', '-y', *map(str, a)], capture_output=True, **k)
    if r.returncode: die('ffmpeg: ' + r.stderr.decode('utf8', 'ignore')[-600:])
    return r
def audio(path, rate=SR, ch=2):
    import numpy as np
    return np.frombuffer(ff('-i', path, '-vn', '-ac', ch, '-ar', rate, '-f', 'f32le', '-').stdout, np.float32).reshape(-1, ch).copy()
def whisper():
    from faster_whisper import WhisperModel
    return WhisperModel('large-v3-turbo', device='cpu', compute_type='int8')
def sheet(items, out, cols=6, w=300):
    from PIL import Image, ImageDraw, ImageFont
    h = w*16//9; S = Image.new('RGB', (cols*w, -(-len(items)//cols)*h)); f = ImageFont.truetype(str(ENG/'fonts/Cairo-Black.ttf'), 30)
    for i, (label, p) in enumerate(items):
        S.paste(Image.open(p).convert('RGB').resize((w, h)), (i % cols*w, i//cols*h))
        ImageDraw.Draw(S).text((i % cols*w+8, i//cols*h), label, font=f, fill='#f22', stroke_width=3, stroke_fill='#fff')
    S.save(out, quality=88)
def job(name):
    d = ROOT/'work'/name
    if not d.is_dir(): die(f'no job called {name}; run "new" first')
    return d
fn = lambda n: f'{n:05d}'

# ---------- new ----------
def windows(m, x, lang, step=2.4, size=3.6):
    """Short overlapping windows: a full pass silently hides repeated sentences, countdowns and fillers."""
    t = 0
    while t < len(x)/16000 - .6:
        s, _ = m.transcribe(x[int(t*16000):int((t+size)*16000)], language=lang, condition_on_previous_text=False, temperature=0)
        print(f'  {t:5.1f}s ', ' '.join(q.text.strip() for q in s), flush=True); t += step
def new(video, name=None, lang='ar'):
    import numpy as np
    v = Path(video).resolve()
    if not v.is_file(): die(f'video not found: {v}')
    name = name or re.sub(r'[^\w-]+', '-', v.stem).strip('-'); d = ROOT/'work'/name
    if d.exists(): die(f'work/{name} already exists; choose another name')
    (d/'src').mkdir(parents=True); (d/'cards').mkdir()
    ff('-i', v, '-vf', f'fps={FPS},scale={W}:{H}:force_original_aspect_ratio=increase:flags=lanczos,crop={W}:{H},format=yuvj420p', '-q:v', 2, '-start_number', 0, d/'src/%05d.jpg')
    ff('-i', v, '-vn', '-ac', 2, '-ar', SR, d/'raw.wav')
    n = len(list((d/'src').iterdir())); T = n/FPS; x = audio(d/'raw.wav', 16000, 1)[:, 0]
    pick = [min(n-1, round(i*n/18)) for i in range(18)]; sheet([(f'{i/FPS:.1f}s', d/'src'/(fn(i)+'.jpg')) for i in pick], d/'sheet.jpg')
    m = whisper(); seg, _ = m.transcribe(x, language=lang, word_timestamps=True, condition_on_previous_text=False, temperature=0)
    words = [[w.word.strip(), round(float(w.start), 2), round(float(w.end), 2)] for s in seg for w in s.words]
    (d/'words.json').write_text(json.dumps(words, ensure_ascii=False), encoding='utf8')
    (d/'job.json').write_text(json.dumps(dict(frames=n, lang=lang, title=v.stem), ensure_ascii=False), encoding='utf8')
    print(f'job: {name}   length: {T:.2f}s   frames: {n}\nWORDS (source seconds):'); print(' '.join(f'{w}[{a}-{b}]' for w, a, b in words))
    print('SHORT WINDOWS (compare: repeats and fillers show here):'); windows(m, x, lang)
    print('OPENING SOUND, dB per 50 ms (a burst, a gap below -40, then speech = countdown or "uh"; cut it):')
    print(' '.join(f'{k*.05:.2f}:{20*np.log10(np.sqrt((x[k*800:k*800+800]**2).mean())+1e-6):.0f}' for k in range(min(50, len(x)//800))))
    print(f'NEXT: look at {d/"sheet.jpg"}, then write {d/"edit.json"}')

# ---------- edit.json (source seconds) -> cfg.js (output seconds) ----------
def mapper(cuts):
    def m(t):
        f, o = t*FPS, 0
        for a, b in cuts:
            if f < a: return round(o/FPS, 3)
            if f < b: return round((o+f-a)/FPS, 3)
            o += b-a
        return round(o/FPS+1, 3)            # after the end: stays on screen to the last frame
    return m
def build(d):
    p = d/'edit.json'
    if not p.exists(): die(f'write {p} first (see example.json in the style folder)')
    E = json.loads(p.read_text(encoding='utf8')); style = E.get('style')
    if style not in style_names(): die(f'"style" in edit.json must be one of: {", ".join(style_names())}')
    J = json.loads((d/'job.json').read_text(encoding='utf8'))
    cuts = [[round(a*FPS), min(J['frames'], round(b*FPS))] for a, b in E['keep']]
    if any(a >= b for a, b in cuts) or any(cuts[i][1] > cuts[i+1][0] for i in range(len(cuts)-1)): die('"keep" ranges must be in order and not overlap')
    m = mapper(cuts); s0 = cuts[0][0]/FPS; start = lambda t: -.3 if t <= s0 else m(t); N = sum(b-a for a, b in cuts); T = []
    for w in E['words']:
        small = w.get('small', False); t = [w['text'], w.get('size', 66 if small else 300), w.get('x', 540), w.get('y', 270 if small else 480), start(w['in']), m(w['out']), w.get('layer', 'back'), w.get('color', '#ffffff' if small else 'main'), small]
        if t[4] >= t[5]: die(f'the word "{w["text"]}" ends before it starts, or sits inside a part you cut')
        T.append(t)
    for c in E.get('cards', []):
        if not (d/'cards'/c['image']).is_file(): die(f'missing picture: work/{d.name}/cards/{c["image"]}')
    sc = [m(t) for t in E.get('scenes', [])]
    g = lambda c: 'linear-gradient(270deg,'+','.join(c)+')'
    C = dict(cuts=cuts, N=N, ltr=J['lang'] != 'ar', col={k: g(v) for k, v in E['colors'].items()}, acc=E['accent'], night=E['night'], scrim=E['shade'], shadow='0 0 22px #ffffffcc' if E.get('light') else '0 3px 18px #000a',
        S=[0]+sc+[N/FPS+.1], hits=sc, T=T,
        dark=[[m(x['in']), m(x['out']), x.get('scale', 1.2), x.get('head_x', 540), x.get('feet_y', 1700), x.get('shift', 60), x.get('bright', 1.2)] for x in E.get('dark', [])],
        C=[[c['image'], c['x'], c['y'], c['w'], c['h'], m(c['in']), m(c['out']), c.get('tilt', 4)] for c in E.get('cards', [])],
        chips=[[c['icon'], c['x'], c['y'], m(c['in']), m(c['out']), c.get('color', '#ffffff')] for c in E.get('icons', [])])
    shutil.copy(STY/style/'edit.html', d/'edit.html')
    if not (d/'fonts').exists(): shutil.copytree(ENG/'fonts', d/'fonts')
    (d/'cfg.js').write_text('window.CFG='+json.dumps(C, ensure_ascii=False), encoding='utf8')
    return C

# ---------- cutout ----------
def cutout(name):
    import numpy as np, onnxruntime as ort, time; from PIL import Image
    d = job(name); C = build(d); out = d/'person'; out.mkdir(exist_ok=True); s = ort.InferenceSession(str(RVM), providers=['CPUExecutionProvider']); done = 0; t0 = time.time()
    for a, b in C['cuts']:
        r = [np.zeros((1, 1, 1, 1), np.float32)]*4
        for warmup in range(3): r = matte(s, np, Image, d/'src'/(fn(a)+'.jpg'), r)[1]       # let the model settle on the first frame
        for f in range(a, b):
            pha, r = matte(s, np, Image, d/'src'/(fn(f)+'.jpg'), r); im = Image.open(d/'src'/(fn(f)+'.jpg')).convert('RGB')
            im.putalpha(Image.fromarray(pha)); im.save(out/(fn(f)+'.png'), compress_level=1); done += 1
            if done % 60 == 0: print(f'  {done}/{C["N"]}  about {(time.time()-t0)/done*(C["N"]-done)/60:.1f} min left', flush=True)
    pick = [src_frame(C, round(i*(C['N']-1)/11)) for i in range(12)]; tmp = d/'cut'; tmp.mkdir(exist_ok=True); items = []
    for f in pick:
        im = Image.open(out/(fn(f)+'.png')); g = Image.new('RGB', im.size, '#17a34a'); g.paste(im, mask=im.getchannel('A')); q = tmp/(fn(f)+'.jpg'); g.save(q); items.append((f'{f/FPS:.1f}s', q))
    sheet(items, d/'cutout.jpg'); print(f'NEXT: look at {d/"cutout.jpg"} (hands, hair and head must be whole), then preview')
def matte(s, np, Image, path, r):
    x = np.asarray(Image.open(path).convert('RGB'), np.float32).transpose(2, 0, 1)[None]/255
    _, pha, *r = s.run(None, dict(src=x, r1i=r[0], r2i=r[1], r3i=r[2], r4i=r[3], downsample_ratio=np.array([.3], np.float32)))
    return (np.clip((pha[0, 0]-.04)/.92, 0, 1)*255).astype(np.uint8), r
def src_frame(C, f):
    for a, b in C['cuts']:
        if f < b-a: return a+f
        f -= b-a
    return C['cuts'][-1][1]-1

# ---------- draw ----------
async def browser(p):
    for ch in ('chrome', 'msedge', None):
        try: return await p.chromium.launch(channel=ch, args=['--allow-file-access-from-files', '--force-color-profile=srgb'])
        except Exception as e: err = e
    raise err
def draw(d, page, out, frames):
    import asyncio; from playwright.async_api import async_playwright
    out.mkdir(exist_ok=True); todo = list(frames); total = len(todo); errs = []
    async def worker(p):
        b = await browser(p); g = await b.new_page(viewport=dict(width=W, height=H)); g.on('pageerror', lambda e: errs.append(str(e)))
        await g.goto((d/page).as_uri()); await g.wait_for_function('!!window.seek', timeout=30000)
        while todo and not errs:
            f = todo.pop(0); await g.evaluate('f=>seek(f)', f); await g.screenshot(path=out/(fn(f)+'.jpg'), type='jpeg', quality=95)
            if (total-len(todo)) % 150 == 0: print(f'  {page} {total-len(todo)}/{total}', flush=True)
        await b.close()
    async def go():
        async with async_playwright() as p: await asyncio.gather(*[worker(p) for _ in range(max(1, min(4, (os.cpu_count() or 2)//2, total)))])
    try: asyncio.run(go())
    except Exception as e: die(f'{page}: {errs or e}')
    if errs: die(f'{page}: {errs[0]}')
def need_person(d, C):
    miss = [f for a, b in C['cuts'] for f in range(a, b) if not (d/'person'/(fn(f)+'.png')).exists()]
    if miss: die(f'{len(miss)} frames have no cutout yet; run: cutout {d.name}')
def preview(name, times):
    d = job(name); C = build(d); need_person(d, C); fr = sorted({min(C['N']-1, max(0, round(float(t)*FPS))) for t in times.split(',')})
    draw(d, 'edit.html', d/'still', fr); sheet([(f'{f/FPS:.1f}s', d/'still'/(fn(f)+'.jpg')) for f in fr], d/'preview.jpg'); print(f'{C["N"]/FPS:.1f}s video. LOOK AT {d/"preview.jpg"}')

# ---------- sound: voice + effects made here from noise and sine waves, no sound files ----------
def mix(d, C):
    import numpy as np
    raw = audio(d/'raw.wav'); out = np.zeros((round(C['N']/FPS*SR), 2), np.float32); parts = []
    for a, b in C['cuts']:
        x = raw[int(a/FPS*SR):int(b/FPS*SR)].copy(); k = min(400, len(x)//2)
        if k: x[:k] *= np.linspace(0, 1, k)[:, None]; x[-k:] *= np.linspace(1, 0, k)[:, None]
        parts.append(x)
    v = np.concatenate(parts)[:len(out)]; v *= .126/max(1e-6, np.sqrt((v**2).mean())); out[:len(v)] += v
    rng = np.random.default_rng(7); T = lambda s: np.arange(int(s*SR))/SR
    def whoosh(deep):
        t = T(.7); n = np.cumsum(rng.standard_normal(len(t))) if deep else rng.standard_normal(len(t)); k = 900 if deep else 60
        n = n-np.convolve(n, np.ones(k)/k, 'same'); n = np.convolve(n, np.ones(12)/12, 'same'); return n*np.exp(-((t-.32)/.11)**2), .32
    click = lambda: (np.sin(2*np.pi*2100*T(.05))*np.exp(-T(.05)*130), 0)
    pop = lambda: (np.sin(2*np.pi*np.cumsum(380+900*T(.12)/.12)/SR)*np.exp(-T(.12)*34), 0)
    sub = lambda: (np.sin(2*np.pi*np.cumsum(38+55*np.exp(-T(.9)*5))/SR)*np.exp(-T(.9)*4), 0)
    dk = [x[0] for x in C['dark']]; big = [t for t in C['T'] if not t[8]]
    ev = [(whoosh(t in dk), t, -15 if t in dk else -19) for t in C['hits']]+[(click(), t[4]+.05, -24) for t in big if t[4] > 0 and all(abs(t[4]-h) > .18 for h in C['hits'])]
    ev += [(pop(), k+.1, -22) for k in [c[5] for c in C['C']]+[c[3] for c in C['chips']]]+([(sub(), big[-1][4]+.1, -17)] if big else [])
    for (x, lead), t, db in ev:
        x = (x/np.abs(x).max()*10**(db/20)).astype(np.float32); q = int((t-lead)*SR)
        if q < 0: x = x[-q:]; q = 0
        x = x[:max(0, len(out)-q)]; out[q:q+len(x)] += x[:, None]
    (d/'mix.f32').write_bytes(out.tobytes()); inp = ['-f', 'f32le', '-ac', 2, '-ar', SR, '-i', d/'mix.f32']; ln = 'loudnorm=I=-14:TP=-1.5:LRA=11'
    r = ff(*inp, '-af', ln+':print_format=json', '-f', 'null', '-').stderr.decode('utf8', 'ignore'); q = lambda k: re.search(k+r'" : "([-\d.]+)', r)[1]
    ff(*inp, '-af', f'{ln}:linear=true:measured_I={q("input_i")}:measured_TP={q("input_tp")}:measured_LRA={q("input_lra")}:measured_thresh={q("input_thresh")}:offset={q("target_offset")}', '-ar', SR, d/'mix.wav')

# ---------- render + check ----------
def render(name):
    d = job(name); C = build(d); need_person(d, C); J = json.loads((d/'job.json').read_text(encoding='utf8')); mix(d, C); made = []
    for page, sub, tail in (('edit.html', 'ed', 'Edit'),):
        shutil.rmtree(d/sub, ignore_errors=True); draw(d, page, d/sub, range(C['N'])); tmp = d/(sub+'.mp4')
        ff('-framerate', FPS, '-i', d/sub/'%05d.jpg', '-i', d/'mix.wav', '-vf', 'scale=out_color_matrix=bt709:out_range=tv,format=yuv420p', '-c:v', 'libx264', '-preset', 'medium', '-crf', 18, '-maxrate', '12M', '-bufsize', '18M', '-colorspace', 'bt709', '-color_primaries', 'bt709', '-color_trc', 'bt709', '-c:a', 'aac', '-b:a', '256k', '-t', C['N']/FPS, '-movflags', '+faststart', tmp)
        r = ff('-i', tmp, '-vf', 'freezedetect=n=0.0005:d=0.4,blackdetect=d=0.1', '-af', 'ebur128=peak=true', '-f', 'null', '-').stderr.decode('utf8', 'ignore')
        bad = re.findall(r'(?:freeze_start: |black_start:)[\d.]+', r); n = int(re.findall(r'frame=\s*(\d+)', r)[-1])
        out = ROOT/'Output'/f'{J["title"]} - {tail}.mp4'; k = 2
        while out.exists(): out = ROOT/'Output'/f'{J["title"]} - {tail} {k}.mp4'; k += 1
        out.parent.mkdir(exist_ok=True); shutil.copy(tmp, out); made.append(out)
        print(f'{out.name}: {n}/{C["N"]} frames, {re.findall(r"I:\s+(\S+ LUFS)", r)[-1]}, peak {re.findall(r"Peak:\s+(\S+ dBFS)", r)[-1]}, frozen or black: {bad or "none"}')
    print('WHAT THE FINAL VIDEO SAYS (must match the captions, no repeats):'); windows(whisper(), audio(made[0], 16000, 1)[:, 0], J['lang'])
    fr = [round(i*(C['N']-1)/11) for i in range(12)]; sheet([(f'{f/FPS:.1f}s', d/'ed'/(fn(f)+'.jpg')) for f in fr], d/'final.jpg'); print(f'LOOK AT {d/"final.jpg"} before saying it is done')

def selftest():
    m = mapper([[30, 60], [90, 150]])
    assert [m(1), m(1.5), m(2.5), m(3), m(4), m(9)] == [0, .5, 1, 1, 2, 4], 'mapper'
    C = dict(cuts=[[30, 60], [90, 150]]); assert [src_frame(C, f) for f in (0, 29, 30, 89, 200)] == [30, 59, 90, 149, 149]
    print('selftest ok')

if __name__ == '__main__':
    a = sys.argv[1:]; cmds = dict(setup=setup, new=new, cutout=cutout, preview=preview, render=render, selftest=selftest, styles=styles, _warm=warm)
    if not a or a[0] not in cmds: print(__doc__); sys.exit(1)
    if a[0] not in ('setup', 'selftest', 'styles') and Path(sys.prefix).resolve() != VENV.resolve():
        if not PY.exists() or not RVM.exists(): die('run setup first')
        sys.exit(subprocess.run([str(PY), __file__, *a]).returncode)
    import inspect
    try: inspect.signature(cmds[a[0]]).bind(*a[1:])
    except TypeError as e: die(f'wrong arguments for {a[0]}: {e}')
    cmds[a[0]](*a[1:]); sys.stdout.flush(); sys.stderr.flush()
    os._exit(0)                              # the speech library can crash Windows while it unloads, after all work is done
