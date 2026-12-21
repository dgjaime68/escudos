#!/usr/bin/env python3
"""Descomprime los zip de subir/ dentro de canales/ con nombres normalizados.

- Minúsculas, sin tildes ni espacios (espacios y _ pasan a -), solo a-z 0-9 y -.
- Conserva las subcarpetas (también normalizadas).
- Solo acepta png, jpg, jpeg y webp; lo demás se ignora y queda en el informe.
- Reduce imágenes de más de 256 px (si Pillow está disponible).
- Borra el zip al terminar y escribe canales/INFORME.md.
"""
import glob, os, re, sys, unicodedata, zipfile, io

SRC = 'subir'
DST = 'canales'
OK = {'.png', '.jpg', '.jpeg', '.webp'}
MAXPX = 256

try:
    from PIL import Image
except Exception:
    Image = None


def norm(s):
    s = unicodedata.normalize('NFKD', s)
    s = ''.join(c for c in s if not unicodedata.combining(c)).lower()
    s = re.sub(r'[\s_]+', '-', s)
    s = re.sub(r'[^a-z0-9-]', '', s)
    return re.sub(r'-+', '-', s).strip('-')


def shrink(data, ext):
    if Image is None:
        return data
    try:
        im = Image.open(io.BytesIO(data))
        if max(im.size) <= MAXPX:
            return data
        im.thumbnail((MAXPX, MAXPX))
        out = io.BytesIO()
        fmt = {'.png': 'PNG', '.jpg': 'JPEG', '.jpeg': 'JPEG', '.webp': 'WEBP'}[ext]
        if fmt == 'JPEG' and im.mode != 'RGB':
            im = im.convert('RGB')
        im.save(out, fmt)
        return out.getvalue()
    except Exception:
        return data


def main():
    zips = sorted(glob.glob(os.path.join(SRC, '*.zip')) + glob.glob(os.path.join(SRC, '*.ZIP')))
    if not zips:
        print('No hay zip en subir/')
        return
    nuevos, sobre, ignor, renom, errores = [], [], [], [], []
    for z in zips:
        try:
            zf = zipfile.ZipFile(z)
        except Exception as e:
            errores.append(f'{os.path.basename(z)}: no se pudo abrir ({e})')
            continue
        for info in zf.infolist():
            if info.is_dir():
                continue
            parts = [p for p in info.filename.replace('\\', '/').split('/') if p]
            if not parts or '..' in parts or any(p.startswith('.') or p == '__MACOSX' for p in parts):
                continue
            base, ext = os.path.splitext(parts[-1])
            ext = ext.lower()
            if ext not in OK:
                ignor.append(info.filename)
                continue
            dirs = [norm(p) for p in parts[:-1]]
            dirs = [d for d in dirs if d]
            name = norm(base)
            if not name:
                ignor.append(info.filename + ' (nombre vacío)')
                continue
            rel = os.path.join(*dirs, name + ext) if dirs else name + ext
            dest = os.path.join(DST, rel)
            os.makedirs(os.path.dirname(dest), exist_ok=True)
            data = shrink(zf.read(info), ext)
            (sobre if os.path.exists(dest) else nuevos).append(rel)
            with open(dest, 'wb') as f:
                f.write(data)
            if '/'.join(parts) != rel.replace(os.sep, '/'):
                renom.append(f'{info.filename} → {rel}')
        zf.close()
        os.remove(z)
    # duplicados de nombre entre carpetas distintas
    seen = {}
    for root, _, files in os.walk(DST):
        for fn in files:
            if fn == 'INFORME.md':
                continue
            seen.setdefault(os.path.splitext(fn)[0], []).append(os.path.join(root, fn))
    dup = {k: v for k, v in seen.items() if len(v) > 1}
    L = ['# Informe de logos de canales', '',
         f'- Nuevos: **{len(nuevos)}**',
         f'- Reemplazados: **{len(sobre)}**',
         f'- Renombrados: **{len(renom)}**',
         f'- Ignorados: **{len(ignor)}**',
         f'- Nombres repetidos en distintas carpetas: **{len(dup)}**', '']
    def sec(t, items, lim=300):
        if items:
            L.append(f'## {t}')
            L.extend(f'- {i}' for i in items[:lim])
            if len(items) > lim:
                L.append(f'- … y {len(items) - lim} más')
            L.append('')
    sec('Errores', errores)
    sec('Ignorados (no son png/jpg/webp o nombre vacío)', ignor)
    sec('Renombrados', renom)
    sec('Reemplazados', sobre)
    sec('Repetidos en varias carpetas', [f'{k}: ' + ', '.join(v) for k, v in sorted(dup.items())])
    os.makedirs(DST, exist_ok=True)
    open(os.path.join(DST, 'INFORME.md'), 'w').write('\n'.join(L) + '\n')
    print('\n'.join(L[:8]))


main()
