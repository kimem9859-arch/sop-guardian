import sys, os, pickle
DEMO = "/home/pi/sop-project/Rpi5/Demo"
sys.path.insert(0, DEMO); sys.path.insert(0, DEMO + "/test")
import measure_report as MR, measure_count as MC
M = DEMO + "/measure/"
TUNE = ["20261011_154012_장소1_위반", "20261011_161939_장소1_위반", "20261011_163528_장소1_장갑",
        "20261011_181841_장소1_장갑", "20261010_185933_장소1_정상", "20261010_191404_장소1_음성끔"]
HOLD = ["폐기/20261010_201441_장소1_위반", "폐기/20261010_202036_장소1_위반", "폐기/20261010_210720_장소1_위반",
        "폐기/20261011_180504_장소1_음성"]
OUT = os.path.dirname(os.path.abspath(__file__))
if __name__ == "__main__":
    allS = {}
    for name in TUNE + HOLD:
        try:
            S = MR.load_session(M + name)
        except Exception as e:
            print("FAIL", name, repr(e)); continue
        S.pop("rec", None)
        full = S.pop("full", None)
        allS[name] = S
        vp = MC.v_prevent(S)
        print(name, "frames", len(S["frames"]), "fsm", len(S["fsm"]), "prevent", vp, "normal", {k: v for k, v in MC.v_normal(S).items() if k != 'alarms'})
    with open(OUT + "/sessions.pkl", "wb") as f:
        pickle.dump(allS, f)
