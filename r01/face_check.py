"""Fixed 1080p development crops. Report display and linear RGB MAE separately."""
from pathlib import Path
import json, sys
import numpy as np
from PIL import Image
import OpenEXR

# Fixed windows include both features and nearby skin. No segmentation or registration.
windows = [
    (828, 375, 1110, 674),
    (753, 387, 1020, 647),
    (915, 387, 1135, 690),
    (828, 375, 1110, 680),
]
details = {
    'brows': (838, 389, 1105, 430),
    'eyes': (824, 438, 1097, 499),
    'midface': (835, 510, 1090, 610),
    'lips': (893, 607, 1025, 658),
    'side_cheek': (984, 560, 1056, 647),
}

def measure(ref, paths):
    result = {}
    for i, box in enumerate(windows):
        exr = OpenEXR.File(str(ref / f'{i}.exr')).channels()
        truth = next(v.pixels[:,:,:3] for v in exr.values() if v.pixels.ndim == 3)
        display = np.asarray(Image.open(ref / f'{i}.png').convert('RGB')) / 255.
        crops = {f'face{i}': box}
        if i == 0:
            crops.update({k:v for k,v in details.items() if k != 'side_cheek'})
        if i == 1:
            crops['side_cheek'] = details['side_cheek']
        for path in paths:
            linear = np.memmap(path / f'{i}.linear', '<f4', mode='r', shape=(1080,1920,4))
            rendered = np.asarray(Image.open(path / f'view{i}.png').convert('RGB')) / 255.
            for key, (x,y,w,h) in crops.items():
                roi = np.s_[y:h,x:w,:3]
                result.setdefault(key, []).append([
                    float(np.abs(a[roi]-b[roi]).mean())
                    for a,b in [(rendered,display),(linear,truth)]])
    result['mean_face'] = np.mean([result[f'face{i}'] for i in range(4)],axis=0).tolist()
    return result

if __name__ == '__main__':
    ref, *paths = map(Path, sys.argv[1:])
    print(json.dumps(measure(ref, paths), allow_nan=False, indent=2))
