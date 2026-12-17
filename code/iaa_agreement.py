"""Inter-annotator agreement on six full scenes (annotator 1 = reference masks, annotator 2 = second annotation).

Usage: python iaa_agreement.py data/annotations/annotator1 data/annotations/annotator2 <dir_out> [<dir_png>]
<dir_png>: optional folder with the 8-bit true-colour PNG renderings (<scene>.png) used for annotation.
Without it, the agreement is computed but the image check and the map figure are skipped.
Same rasterisation as the reference masks (cv2.fillPoly, drawing order, last polygon wins).
Reads the source annotations only; nothing is modified. Pixels unlabelled by either annotator are excluded.
"""
import glob
import hashlib
import json
import os
import sys

import cv2
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.patches import Patch

dir_a, dir_b, out = sys.argv[1:4]
dir_png = sys.argv[4] if len(sys.argv) > 4 else None
os.makedirs(os.path.join(out, 'masks_annotator2'), exist_ok=True)
NAMES = ['nodata', 'water', 'urban', 'agriculture', 'forest', 'rangeland', 'barren']
IDS = {n: i for i, n in enumerate(NAMES)}
PAL = np.array([[0, 0, 0], [30, 110, 220], [220, 40, 40], [140, 220, 90], [20, 110, 40], [200, 190, 110], [240, 220, 170]], np.uint8)
SCENES = ['Urbain_Dense_P02', 'Agriculture_Irriguee_P06', 'Foret_et_Montagne_P00',
          'Desert_et_Sol_Nu_P02', 'Zones_Humides_Eau_P03', 'Littoral_et_Ports_P03']
TITLES = ['Dense urban', 'Irrigated agriculture', 'Forest & mountain', 'Desert & bare soil', 'Wetlands & water', 'Coast & ports']
plt.rcParams.update({'pdf.fonttype': 42, 'ps.fonttype': 42, 'font.size': 9})


def raster(path):
    d = json.load(open(path, encoding='utf-8'))
    m = np.zeros((d['imageHeight'], d['imageWidth']), np.uint8)
    for s in d['shapes']:
        assert s['shape_type'] == 'polygon', s['shape_type']
        cv2.fillPoly(m, [np.array(s['points'], np.int32)], IDS[s['label'].lower().strip()])
    return m, len(d['shapes'])


def confusion(a, b):
    v = (a > 0) & (b > 0)
    return np.bincount((a[v].astype(int) - 1) * 6 + b[v] - 1, minlength=36).reshape(6, 6)


def metrics(c):
    n, tp, r, k = c.sum(), np.diag(c), c.sum(1), c.sum(0)
    oa, pe = tp.sum() / n, (r * k).sum() / n ** 2
    with np.errstate(invalid='ignore', divide='ignore'):
        f1, iou = 2 * tp / (r + k), tp / (r + k - tp)
    return {'OA': oa, 'kappa': (oa - pe) / (1 - pe), 'mIoU': np.nanmean(iou), 'macroF1': np.nanmean(f1),
            **{'F1_' + NAMES[i + 1]: f1[i] for i in range(6)}}


def blocks(m, k):
    """Majority label per k x k block, ignoring unlabelled pixels (0 if less than half of the block is labelled, as in the notebook)."""
    h, w = m.shape[0] // k * k, m.shape[1] // k * k
    cnt = np.stack([(m[:h, :w] == c).reshape(h // k, k, w // k, k).sum((1, 3)) for c in range(1, 7)])
    return np.where(cnt.sum(0) >= 0.5 * k * k, cnt.argmax(0) + 1, 0).astype(np.uint8)


rows, confs, masks, multi = [], {}, {}, {k: np.zeros((6, 6), int) for k in (3, 5, 10)}
for s in SCENES:
    pa, pb = os.path.join(dir_a, s + '.json'), os.path.join(dir_b, s + '.json')
    (a, na), (b, nb) = raster(pa), raster(pb)
    assert a.shape == b.shape, s
    for p in (pa, pb):
        assert os.path.basename(json.load(open(p, encoding='utf-8'))['imagePath']) == s + '.png', f'{s}: different source images'
    cv2.imwrite(os.path.join(out, 'masks_annotator2', s + '.png'), b)
    c = confusion(a, b); confs[s] = c; masks[s] = (a, b)
    off = c.copy(); np.fill_diagonal(off, 0); i, j = np.unravel_index(off.argmax(), off.shape)
    rows.append({'scene': s, 'polygons_A1': na, 'polygons_A2': nb, 'labelled_by_both_pct': 100 * c.sum() / a.size,
                 'unlabelled_A2_pct': 100 * (b == 0).mean(), **metrics(c),
                 'top_confusion': f'{NAMES[i + 1]} (A1) -> {NAMES[j + 1]} (A2)', 'top_confusion_pct': 100 * off.max() / c.sum(),
                 'md5_json_A2': hashlib.md5(open(pb, 'rb').read()).hexdigest()})
    for k in multi:
        multi[k] += confusion(blocks(a, k), blocks(b, k))

total = sum(confs.values())
df = pd.DataFrame(rows)
loo = pd.DataFrame([{'left_out': s, **metrics(total - confs[s])} for s in SCENES])
land = total[1:, 1:]  # pixels that neither annotator labelled water
n = land.sum(); oa = np.trace(land) / n; pe = (land.sum(0) * land.sum(1)).sum() / n ** 2
summary = {'pooled': metrics(total), 'n_pixels': int(total.sum()),
           'labelled_by_both_pct': 100 * total.sum() / sum(m[0].size for m in masks.values()),
           'land_only': {'OA': oa, 'kappa': (oa - pe) / (1 - pe)},
           'scene_mean_OA': df.OA.mean(), 'scene_mean_kappa': df.kappa.mean(),
           'blocks': {k: metrics(v) for k, v in multi.items()}}
df.to_csv(os.path.join(out, 'iaa_per_scene.csv'), index=False)
loo.to_csv(os.path.join(out, 'iaa_leave_one_scene_out.csv'), index=False)
pd.DataFrame(total, index=['A1_' + x for x in NAMES[1:]], columns=['A2_' + x for x in NAMES[1:]]).to_csv(os.path.join(out, 'iaa_confusion_pixels.csv'))
json.dump(summary, open(os.path.join(out, 'iaa_summary.json'), 'w'), indent=1, default=float)

# Figure 1: pooled confusion matrix, normalised by annotator 1
cn = 100 * total / total.sum(1, keepdims=True)
fig, ax = plt.subplots(figsize=(4.6, 4.0))
im = ax.imshow(cn, cmap='Blues', vmin=0, vmax=100)
for i in range(6):
    for j in range(6):
        ax.text(j, i, f'{cn[i, j]:.1f}', ha='center', va='center', color='white' if cn[i, j] > 55 else 'black', fontsize=8)
lab = [x.capitalize() for x in NAMES[1:]]
ax.set_xticks(range(6), lab, rotation=35, ha='right'); ax.set_yticks(range(6), lab)
ax.set_xlabel('Annotator 2'); ax.set_ylabel('Annotator 1 (reference masks)')
fig.colorbar(im, ax=ax, label='% of annotator 1 pixels', fraction=0.046)
for e in ('pdf', 'png'):
    fig.savefig(os.path.join(out, 'fig_iaa_confusion.' + e), dpi=300, bbox_inches='tight')
plt.close(fig)

# Figure 2: image, both annotations, disagreement (needs the PNG renderings)
if dir_png is None:
    print('No PNG folder given: map figure skipped.')
else:
  fig, axes = plt.subplots(6, 4, figsize=(7.2, 11.2))
  for r, s in enumerate(SCENES):
      a, b = masks[s]
      rgb = cv2.cvtColor(cv2.imread(os.path.join(dir_png, s + '.png')), cv2.COLOR_BGR2RGB)
      dis = np.full(a.shape + (3,), 235, np.uint8); dis[(a != b)] = (200, 30, 30); dis[(a == 0) | (b == 0)] = 0
      small = lambda x, f: cv2.resize(x, (700, 700), interpolation=f)
      for c, x in enumerate([small(rgb, cv2.INTER_AREA), small(PAL[a], cv2.INTER_NEAREST), small(PAL[b], cv2.INTER_NEAREST), small(dis, cv2.INTER_NEAREST)]):
          axes[r, c].imshow(x); axes[r, c].set_xticks([]); axes[r, c].set_yticks([])
          if r == 0:
              axes[r, c].set_title(['Sentinel-2 RGB', 'Annotator 1', 'Annotator 2', 'Disagreement'][c], fontsize=9)
      axes[r, 0].set_ylabel(TITLES[r], fontsize=8)
      axes[r, 3].set_xlabel(f'OA {df.OA[r]:.3f}, kappa {df.kappa[r]:.3f}', fontsize=7.5)
  fig.legend(handles=[Patch(facecolor=PAL[i] / 255, edgecolor='grey', label='Unlabelled' if i == 0 else NAMES[i].capitalize()) for i in (1, 2, 3, 4, 5, 6, 0)]
             + [Patch(facecolor=(200 / 255, 30 / 255, 30 / 255), label='Disagreement (right column)')], loc='lower center', ncol=4, fontsize=8, frameon=False)
  fig.subplots_adjust(left=0.04, right=0.99, top=0.97, bottom=0.075, wspace=0.03, hspace=0.12)
  fig.savefig(os.path.join(out, 'fig_iaa_maps.pdf'), dpi=300); fig.savefig(os.path.join(out, 'fig_iaa_maps.jpg'), dpi=300)

pd.set_option('display.width', 250, 'display.max_columns', 40)
print(df.drop(columns='md5_json_A2').round(3).T.to_string()); print(loo.round(3).to_string())
print(json.dumps(summary, indent=1, default=float)); print(np.round(cn, 1)); print(np.round(100 * total / total.sum(0), 1)); print(np.round(100 * total / total.sum(), 2))
