# -*- coding: utf-8 -*-
"""A股第十五轮：限售解禁、两融、龙虎榜。先 py dl15.py 下载数据，再 py r15.py（写 results/results15.json）。
规则见《事先登记_A股第十五轮.md》。成本、涨跌停、统计量沿用第一轮（engine1）。"""
import json, os, gzip, gc, glob
import numpy as np
import pandas as pd
import engine1 as E1
from engine1 import P, D, T, N, VALID, UNIV, CLOSE, LASTV, STAMP, T0, ev_stats, xsec, xs_stats, _exit, CUM_OO
from common import H, COMM, SLIP

E1.THR = 3.4
CODES = list(P["codes"]); CIDX = {c: i for i, c in enumerate(CODES)}
EM = os.path.join(H, "data", "em")
np.seterr(invalid="ignore", divide="ignore")
CUM_CC = np.concatenate([[0.0], np.cumsum(np.log1p(E1.BENCH_CC))])
for _k in ("raw_open", "raw_high", "raw_low", "raw_close", "up", "dn", "ref", "touch_up", "high", "low", "factor"):
    P.pop(_k, None)
for _k in ("R_CO", "R_CC"):
    setattr(E1, _k, None)
gc.collect()
MAIN = np.array([c.startswith("sh60") or c.startswith("sz00") for c in CODES])
MAINM = np.broadcast_to(MAIN, (T, N))
DPOS = {d: i for i, d in enumerate(D)}


def code_of(s):
    s = str(s)
    return ("sh" if s.startswith("6") else "sz") + s


def rows(name):
    with gzip.open(os.path.join(EM, name), "rt", encoding="utf-8") as f:
        for l in f:
            yield json.loads(l)


def tidx(day):
    k = int(np.searchsorted(D, pd.Timestamp(day[:10])))
    return k if k < T else None


def exact(day):
    return DPOS.get(pd.Timestamp(day[:10]))


# ---------------------------------------------------------------- 交易
def trades_cc(ev, cost=1.0):
    """同第二、三轮：t 收盘买（收盘涨停买不进），计划 x0 收盘卖（收盘跌停或停牌顺延）。"""
    out = []
    for t, j, x0 in ev:
        if t < T0 - 30 or t >= T - 1 or x0 <= t: continue
        if not UNIV[t, j] or not VALID[t, j] or P["close_up"][t, j]: continue
        x = None
        for k in range(21):
            y = x0 + k
            if y >= T: break
            if y > LASTV[j]: x, px = y, CLOSE[LASTV[j], j]; break
            if VALID[y, j] and not P["close_dn"][y, j]: x, px = y, P["close"][y, j]; break
        else:
            x, px = y, CLOSE[y, j]
        if x is None: continue
        g = px / P["close"][t, j] - 1
        net = (1 + g) * (1 - cost * (COMM + SLIP + STAMP[x])) / (1 + cost * (COMM + SLIP)) - 1
        out.append((t, j, x, g, net, np.expm1(CUM_CC[x] - CUM_CC[t])))
    return np.array(out) if out else np.zeros((0, 6))


def trades_fixed_noov(entry, hold, cost=1.0):
    """t 收盘出信号，t+1 开盘买，持有 hold 天开盘卖；同一只股票持仓期间不重复进场。"""
    entry = entry & UNIV
    out = []
    for j in np.where(entry.any(0))[0]:
        ts = np.where(entry[:, j])[0]; free = 0; i = 0
        while i < len(ts):
            t = ts[i]
            if t < free: i = np.searchsorted(ts, free); continue
            e = t + 1
            if e >= T - 1 or not VALID[e, j] or P["open_up"][e, j]: i += 1; continue
            x, px = _exit(j, e + hold)
            if x is None: break
            g = px / P["open"][e, j] - 1
            net = (1 + g) * (1 - cost * (COMM + SLIP + STAMP[x])) / (1 + cost * (COMM + SLIP)) - 1
            out.append((e, j, x, g, net, np.expm1(CUM_OO[x] - CUM_OO[e])))
            free = x; i = np.searchsorted(ts, free)
    return np.array(out) if out else np.zeros((0, 6))


# ---------------------------------------------------------------- 数据
def lifts(kind, lo):
    s = set()
    for r in rows("lift.jsonl.gz"):
        c = code_of(r["SECURITY_CODE"]); ty = r["FREE_SHARES_TYPE"] or ""; ratio = r["TOTAL_RATIO"]
        if c not in CIDX or kind not in ty or ratio is None or ratio < lo or not r["FREE_DATE"]: continue
        L = tidx(r["FREE_DATE"])
        if L is not None: s.add((L, CIDX[c]))
    return sorted(s)


def margin():
    zb = np.full((T, N), np.nan, np.float32); ye = np.full((T, N), np.nan, np.float32); sz = np.full((T, N), np.nan, np.float32)
    wk = []
    for f in sorted(glob.glob(os.path.join(EM, "rzrq", "*.jsonl.gz"))):
        t = exact(os.path.basename(f)[:10])
        if t is None: continue
        n = 0
        with gzip.open(f, "rt", encoding="utf-8") as fh:
            for l in fh:
                r = json.loads(l); c = code_of(r["SCODE"])
                if c not in CIDX: continue
                j = CIDX[c]
                if r["RZYE"] is not None: ye[t, j] = r["RZYE"]
                if r["SZ"]: sz[t, j] = r["SZ"]
                if r["RZYEZB"] is not None: zb[t, j] = r["RZYEZB"]
                n += 1
        if n: wk.append(t)
    return zb, ye, sz, np.array(wk)


def org_events():
    net, ratio = {}, {}
    for r in rows("org.jsonl.gz"):
        c = code_of(r["SECURITY_CODE"]); t = exact(r["TRADE_DATE"])
        if c not in CIDX or t is None or r["NET_BUY_AMT"] is None: continue
        k = (t, CIDX[c]); net[k] = r["NET_BUY_AMT"]; ratio[k] = r["RATIO"]
    return net, ratio


def lhb_events():
    best = {}
    for r in rows("lhb.jsonl.gz"):
        c = code_of(r["SECURITY_CODE"]); t = exact(r["TRADE_DATE"]); v = r["DEAL_NET_RATIO"]
        if c not in CIDX or t is None or v is None: continue
        k = (t, CIDX[c]); best[k] = max(best.get(k, -1e9), v)
    return best


def mask(keys):
    m = np.zeros((T, N), bool)
    for t, j in keys: m[t, j] = True
    return m


NAMES = {"O01": "定增解禁后接", "O02": "首发原股东大额解禁后接", "O03": "融资占比最低", "O04": "融资盘刚被平掉",
         "O05": "龙虎榜机构净买入", "O06": "龙虎榜大额净买入（游资跟风）", "O07": "新纳入两融标的"}


def main():
    R = {}

    def ev(key, mk, variants, kind="event"):
        st = ev_stats(mk(1.0)); st["t_cost2"] = ev_stats(mk(2.0))["t"]; z = ev_stats(mk(0.0)); st["mean_cost0"], st["t_cost0"] = z["mean"], z["t"]
        st["variants"] = {k: {kk: ev_stats(f())[kk] for kk in ("mean", "t", "n")} for k, f in variants.items()}
        st["verdict"], st["criteria"] = E1.verdict(st, st["variants"], False); st["kind"] = kind; st["name"] = NAMES[key]; R[key] = st
        print(key, NAMES[key], st["verdict"], "超额 %+.3f%% t %.2f 训练 %.2f 验证 %.2f n %d" % (100 * st["mean"], st["t"], st["t_train"], st["t_val"], st["n"]),
              {k: (round(v["t"], 2), v["n"]) for k, v in st["variants"].items()}, flush=True)

    def xs(key, mk, variants):
        st = xs_stats(*mk(1.0)); st["t_cost2"] = xs_stats(*mk(2.0))["t"]; z = xs_stats(*mk(0.0)); st["mean_cost0"], st["t_cost0"] = z["mean"], z["t"]
        st["variants"] = {k: {kk: xs_stats(*f())[kk] for kk in ("mean", "t")} for k, f in variants.items()}
        st["verdict"], st["criteria"] = E1.verdict(st, st["variants"], False); st["kind"] = "xsec"; st["name"] = NAMES[key]; R[key] = st
        print(key, NAMES[key], st["verdict"], "超额 %+.2f%%/年 t %.2f 训练 %.2f 验证 %.2f" % (100 * st["mean"], st["t"], st["t_train"], st["t_val"]),
              {k: round(v["t"], 2) for k, v in st["variants"].items()}, flush=True)

    # 解禁
    for key, kind, lo, hi in (("O01", "定向增发", 0.05, 0.10), ("O02", "首发原股东", 0.20, 0.30)):
        a, b = lifts(kind, lo), lifts(kind, hi)
        print(key, "事件数", len(a), "（比例更高的变体", len(b), "）", flush=True)
        ev(key, lambda c, a=a: trades_cc([(L + 5, j, L + 25) for L, j in a], c),
           {"L 当天买": lambda a=a: trades_cc([(L, j, L + 20) for L, j in a]),
            "持有 60 天": lambda a=a: trades_cc([(L + 5, j, L + 65) for L, j in a]),
            "占比 ≥ %d%%" % round(hi * 100): lambda b=b: trades_cc([(L + 5, j, L + 25) for L, j in b])}, kind="event_cc")

    # 两融
    zb, ye, sz, wk = margin(); gc.collect()
    print("两融周数", len(wk), "第一周", D[wk[0]].date(), "平均每周股票数", int(np.isfinite(zb[wk]).sum(1).mean()), flush=True)
    zbf = pd.DataFrame(zb).ffill(limit=5).values.astype(np.float32)
    def dchg(k):
        out = np.full((T, N), np.nan, np.float32)
        for i in range(k, len(wk)):
            out[wk[i]] = (ye[wk[i]] - ye[wk[i - k]]) / sz[wk[i]]
        return out
    d4, d8 = dchg(4), dchg(8)
    xs("O03", lambda c: xsec(zb, 0.1, "W", True, cost=c),
       {"20%": lambda: xsec(zb, 0.2, "W", True), "每月": lambda: xsec(zbf, 0.1, "M", True),
        "只要主板": lambda: xsec(zb, 0.1, "W", True, extra=MAINM)})
    xs("O04", lambda c: xsec(d4, 0.1, "W", True, cost=c),
       {"20%": lambda: xsec(d4, 0.2, "W", True), "8 周": lambda: xsec(d8, 0.1, "W", True),
        "只要主板": lambda: xsec(d4, 0.1, "W", True, extra=MAINM)})
    has = np.isfinite(ye[wk]) | np.isfinite(zb[wk])
    first = []
    for j in range(N):
        z = np.where(has[:, j])[0]
        if len(z) and z[0] > 0: first.append((wk[z[0]], j))
    print("O07 新纳入事件数", len(first), flush=True)
    del zb, ye, sz, zbf, d4, d8; gc.collect()
    s7 = mask(first); s7_14 = s7.copy(); s7_14[: np.searchsorted(D, pd.Timestamp("2014-01-01"))] = False

    # 龙虎榜
    net, ratio = org_events()
    s5 = mask([k for k, v in net.items() if v > 0]); s5b = mask([k for k, v in net.items() if v > 0 and (ratio[k] or 0) >= 5])
    print("O05 机构净买入事件数", int(s5.sum()), flush=True)
    ev("O05", lambda c: trades_fixed_noov(s5, 5, c),
       {"持有 20 天": lambda: trades_fixed_noov(s5, 20), "净买入占成交 ≥ 5%": lambda: trades_fixed_noov(s5b, 5),
        "只要主板": lambda: trades_fixed_noov(s5 & MAINM, 5)})
    del s5, s5b; gc.collect()
    best = lhb_events()
    s6 = mask([k for k, v in best.items() if v >= 10]); s6b = mask([k for k, v in best.items() if v >= 20])
    print("O06 事件数", int(s6.sum()), flush=True)
    ev("O06", lambda c: trades_fixed_noov(s6, 5, c),
       {"持有 1 天": lambda: trades_fixed_noov(s6, 1), "占比 ≥ 20%": lambda: trades_fixed_noov(s6b, 5),
        "只要主板": lambda: trades_fixed_noov(s6 & MAINM, 5)})
    del s6, s6b; gc.collect()
    ev("O07", lambda c: trades_fixed_noov(s7, 20, c),
       {"持有 60 天": lambda: trades_fixed_noov(s7, 60), "只看 2014 年以后": lambda: trades_fixed_noov(s7_14, 20),
        "只要主板": lambda: trades_fixed_noov(s7 & MAINM, 20)})

    os.makedirs(os.path.join(H, "results"), exist_ok=True)
    json.dump(R, open(os.path.join(H, "results", "results15.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1,
              default=lambda o: bool(o) if isinstance(o, np.bool_) else float(o))


if __name__ == "__main__":
    main()
