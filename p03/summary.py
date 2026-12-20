"""Aggregate frame means separately from pixel-weighted visibility scores."""
from pathlib import Path
import sys,json
import numpy as np

def summarize(rows):
    def group(items):
        g={'n':len(items)}
        for k in ('p02_roi','p03_roi','p02_skin','p03_skin','p02_oral','p03_oral','p02_lip','p03_lip','no_view_lip',
                  'gloss','fixed_view','frozen','gloss_bright','fixed_view_bright','frozen_bright',
                  'view_response','gloss_reference_mean','gloss_draw_mean','p03_teeth','p03_tongue','clamped_key','skin_visible'):
            v=[r[k] for r in items if r[k] is not None]
            g[k]=float(np.mean(v)) if v else None
        for k in ('empty_pixels','negative','reference_oral','visible_oral','oral_class_match','oral_hit','lip_samples'):
            g[k]=sum(r[k] for r in items)
        for key in ('open','teeth','tongue','gums','wall','liner'):
            count=sum(r[key+'_union'] for r in items)
            g[key+'_iou']=sum(r[key+'_intersection'] for r in items)/count if count else None
        for k,m in [('p03_roi','p02_roi'),('p03_skin','p02_skin'),('gloss','fixed_view'),('gloss','frozen'),('p03_lip','no_view_lip')]:
            g[k+'_vs_'+m]=sum(r[k]<r[m] for r in items)
        return g
    return {k:group([r for r in rows if k=='all' or r['split']==k]) for k in ['all']+sorted({r['split'] for r in rows})}

if __name__=='__main__':
    rows=[]
    for file in sys.argv[1:]:
        rows.extend(json.loads((Path(file)/'scores.json').read_text(encoding='utf8'))['rows'])
    print(json.dumps(summarize(rows),ensure_ascii=False,allow_nan=False,indent=2))
