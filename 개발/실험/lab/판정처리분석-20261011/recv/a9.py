import cv2, glob, os, sys, csv
import numpy as np
sys.path.insert(0,"/home/pi/sop-project/Rpi5/Demo")
import frame_orient
Q=[int(cv2.IMWRITE_JPEG_QUALITY),50]
def enc(im): return len(cv2.imencode(".jpg",im,Q)[1])
ks=[]; A=[]
for d in ["20261011_②A_뒤","20261010_①정상_뒤","20261011_③_전","20261011_②B_전","20261011_충전중_책상","20261010_①정상_직전2"]:
    fs=sorted(glob.glob(os.path.expanduser(f"~/lab/화면검사/{d}/f*.jpg")))[::6][:40]
    for f in fs:
        o=os.path.getsize(f); im=frame_orient.apply(cv2.imread(f)); e=enc(im)
        ks.append(o/e); A.append(e)
    # x264 roundtrip proxy: blur-ish? skip
k=np.median(ks)
print("cam_grab: Q50 재인코딩 중앙 %.1fKB · 원본/Q50 비 중앙 %.2f (p10 %.2f p90 %.2f)"%(np.median(A)/1024,k,np.percentile(ks,10),np.percentile(ks,90)))
fs=sorted(glob.glob("/home/pi/data/review/20260923_공구r1_오탐검토/f*.jpg"))[::8]
B=[enc(cv2.imread(f)) for f in fs]
B=np.array(B)
print("검토 사진(09-23 실콘솔·공구) n=%d Q50 중앙 %.1fKB → 추정 ESP32 %.1fKB (p10 %.1f p90 %.1f)"%(len(B),np.median(B)/1024,np.median(B)*k/1024,np.percentile(B,10)*k/1024,np.percentile(B,90)*k/1024))
c=cv2.VideoCapture("/home/pi/sop-project/Rpi5/Demo/measure/20261009_190228_장소1_시험/녹화_20261009_190358.mp4")
C=[];i=0
while True:
    ok,im=c.read()
    if not ok: break
    if i%5==0: C.append(enc(im))
    i+=1
C=np.array(C)
print("녹화 mp4(10-09 장소1·착용) n=%d Q50 중앙 %.1fKB → 추정 %.1fKB (x264 로 디테일이 줄어 과소추정)"%(len(C),np.median(C)/1024,np.median(C)*k/1024))
