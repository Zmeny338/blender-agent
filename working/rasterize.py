import numpy as np, struct, json
from PIL import Image

data = open('/workspace/working/PERUN.glb','rb').read()
off = 12
while off < len(data):
    clen, ctype = struct.unpack_from('<II', data, off)
    payload = data[off+8:off+8+clen]
    if ctype == 0x4E4F534A: gj = json.loads(payload)
    else: bindata = payload
    off += 8 + clen

def read_acc(i):
    a = gj['accessors'][i]
    bv = gj['bufferViews'][a['bufferView']]
    comp = {'SCALAR':1,'VEC2':2,'VEC3':3}[a['type']]
    dt = {5120:'i1',5121:'u1',5122:'i2',5123:'u2',5125:'u4',5126:'f4'}[a['componentType']]
    count = a['count']; b0 = bv.get('byteOffset',0); bs = bv.get('byteStride')
    if bs is None or bs == comp*np.dtype(dt).itemsize:
        return np.frombuffer(bindata, dtype=np.dtype(dt), count=count*comp, offset=b0).reshape(count,comp)
    raw = np.frombuffer(bindata, dtype=np.uint8, count=(count-1)*bs+comp*np.dtype(dt).itemsize, offset=b0)
    return np.lib.stride_tricks.as_strided(raw.reshape(-1,bs), shape=(count,comp*np.dtype(dt).itemsize), strides=(bs,np.dtype(dt).itemsize)).copy().view(dt).reshape(count,comp)

prim = gj['meshes'][0]['primitives'][0]
pos = read_acc(prim['attributes']['POSITION']).astype(np.float64)
nor = read_acc(prim['attributes']['NORMAL']).astype(np.float64)
uv  = read_acc(prim['attributes']['TEXCOORD_0']).astype(np.float64)
idx = read_acc(prim['indices']).ravel()

H=W=1024
uvp = uv % 1.0
PX = uvp[:,0]*W; PY = (1-uvp[:,1])*H
t0 = idx[0::3]; t1 = idx[1::3]; t2 = idx[2::3]
ax_,ay_ = PX[t0],PY[t0]; bx_,by_ = PX[t1],PY[t1]; cx_,cy_ = PX[t2],PY[t2]
area = (bx_-ax_)*(cy_-ay_)-(cx_-ax_)*(by_-ay_)
keep = np.abs(area) > 1e-9
ax_,ay_,bx_,by_,cx_,cy_,area,t0,t1,t2 = [v[keep] for v in (ax_,ay_,bx_,by_,cx_,cy_,area,t0,t1,t2)]

TILE=32
minx=np.clip((np.minimum.reduce([ax_,bx_,cx_])//TILE).astype(int),0,W//TILE-1)
maxx=np.clip((np.maximum.reduce([ax_,bx_,cx_])//TILE).astype(int),0,W//TILE-1)
miny=np.clip((np.minimum.reduce([ay_,by_,cy_])//TILE).astype(int),0,H//TILE-1)
maxy=np.clip((np.maximum.reduce([ay_,by_,cy_])//TILE).astype(int),0,H//TILE-1)

sump = np.zeros((H,W,3)); sumn = np.zeros((H,W,3)); cnt = np.zeros((H,W))
for ty in range(H//TILE):
    for tx in range(W//TILE):
        sel = (minx<=tx)&(maxx>=tx)&(miny<=ty)&(maxy>=ty)
        if not sel.any(): continue
        AX,AY,BX,BY,CX,CY,AR = ax_[sel],ay_[sel],bx_[sel],by_[sel],cx_[sel],cy_[sel],area[sel]
        ia = np.flatnonzero(sel)   # local tri indices (0..ntri_sel-1)
        ta,tb,tc = t0[sel],t1[sel],t2[sel]  # vertex ids per selected triangle
        gx = np.arange(tx*TILE, tx*TILE+TILE)+0.5
        gy = np.arange(ty*TILE, ty*TILE+TILE)+0.5
        PXP = gx[None,None,:]; PYP = gy[None,:,None]
        BX,CX,BY,CY = BX[:,None,None],CX[:,None,None],BY[:,None,None],CY[:,None,None]
        AX,AY = AX[:,None,None],AY[:,None,None]
        w0 = ((BX-PXP)*(CY-PYP)-(CX-PXP)*(BY-PYP))/AR[:,None,None]
        w1 = ((CX-PXP)*(AY-PYP)-(AX-PXP)*(CY-PYP))/AR[:,None,None]
        w2 = ((AX-PXP)*(BY-PYP)-(BX-PXP)*(AY-PYP))/AR[:,None,None]
        inside = (w0>=-1e-4)&(w1>=-1e-4)&(w2>=-1e-4)   # (ntri_sel,Ht,Wt)
        if not inside.any(): continue
        tri_id,ys,xs = np.nonzero(inside)
        wi0,wi1,wi2 = w0[tri_id,ys,xs],w1[tri_id,ys,xs],w2[tri_id,ys,xs]
        ia_i,ib_i,ic_i = ta[tri_id],tb[tri_id],tc[tri_id]
        gyy = ty*TILE+ys; gxx = tx*TILE+xs
        p = pos[ia_i]*wi0[:,None] + pos[ib_i]*wi1[:,None] + pos[ic_i]*wi2[:,None]
        n = nor[ia_i]*wi0[:,None] + nor[ib_i]*wi1[:,None] + nor[ic_i]*wi2[:,None]
        np.add.at(sump,(gyy,gxx),p); np.add.at(sumn,(gyy,gxx),n); np.add.at(cnt,(gyy,gxx),1)

good = cnt>0
print("covered texels:", int(good.sum()), "of", H*W)
posmap = sump/np.maximum(cnt[...,None],1)
normmap = sumn/np.maximum(cnt[...,None],1)
nl = np.linalg.norm(normmap,axis=2,keepdims=True); normmap = normmap/np.maximum(nl,1e-9)
np.save('/tmp/posmap.npy', np.where(good[...,None],posmap,np.nan))
np.save('/tmp/normmap.npy', np.where(good[...,None],normmap,np.nan))
np.save('/tmp/good.npy', good)

mn,mx = posmap[good].min(0),posmap[good].max(0)
vis = np.zeros((H,W,3),np.uint8)
nm = np.clip((posmap-mn)/(mx-mn+1e-9),0,1)
vis[good] = (nm[good]*255).astype(np.uint8)
Image.fromarray(vis).save('/tmp/posmap.png')
nv = ((normmap+1)/2*255).clip(0,255).astype(np.uint8); nv[~good]=0
Image.fromarray(nv).save('/tmp/normmap.png')
print("done")
