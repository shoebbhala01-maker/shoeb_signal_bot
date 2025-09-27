#!/usr/bin/env python3
import os, time, logging, requests, pyotp
from datetime import datetime, timedelta
from SmartApi import SmartConnect

ANGEL_CLIENT_ID = os.getenv("ANGEL_CLIENT_ID", "")
ANGEL_API_KEY   = os.getenv("ANGEL_API_KEY", "")
ANGEL_PWD       = os.getenv("ANGEL_PASSWORD", "")
ANGEL_TOTP_SEED = os.getenv("ANGEL_TOTP_SEED", "")
TG_BOT_TOKEN = os.getenv("TG_BOT_TOKEN", "")
TG_CHAT_ID   = os.getenv("TG_CHAT_ID", "")

REFRESH_SEC = int(os.getenv("REFRESH_SEC", "60"))
SL_PCT      = float(os.getenv("SL_PCT", "25"))/100.0
RR_T1       = float(os.getenv("RR_T1", "1.5"))
RR_T2       = float(os.getenv("RR_T2", "2.5"))

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
log = logging.getLogger("shoeb-bot")

def send_tg(msg):
    if not TG_BOT_TOKEN or not TG_CHAT_ID:
        return
    try:
        requests.post(f"https://api.telegram.org/bot{TG_BOT_TOKEN}/sendMessage",
                      data={"chat_id": TG_CHAT_ID, "text": msg})
    except Exception as e:
        log.error("TG send fail: %s", e)

def now_ist():
    return (datetime.utcnow() + timedelta(hours=5, minutes=30)).strftime("%Y-%m-%d %H:%M:%S")

class Angel:
    def __init__(self):
        self.obj=None
    def login(self):
        self.obj = SmartConnect(api_key=ANGEL_API_KEY)
        totp = pyotp.TOTP(ANGEL_TOTP_SEED).now()
        data = self.obj.generateSession(ANGEL_CLIENT_ID, ANGEL_PWD, totp)
        if not data.get("data", {}).get("jwtToken"):
            raise RuntimeError(f"Login failed: {data}")
        log.info("Angel login OK")
    def ltp(self, exch,sym,token):
        try:
            d=self.obj.ltpData(exch,sym,token)
            return float(d.get("data",{}).get("ltp"))
        except: return float('nan')

ANGEL=Angel()
INDEX_MAP={
    "NIFTY":{"exchange":"NSE","symbol":"NIFTY 50","token":"26000"},
    "BANKNIFTY":{"exchange":"NSE","symbol":"NIFTY BANK","token":"26009"},
}

def calc_levels(ltp):
    if ltp<=0: return (0,0,0)
    risk=ltp*SL_PCT
    return round(ltp-risk,2), round(ltp+RR_T1*risk,2), round(ltp+RR_T2*risk,2)

def price_signal(inst):
    s1=ANGEL.ltp(**INDEX_MAP[inst])
    time.sleep(5)
    s2=ANGEL.ltp(**INDEX_MAP[inst])
    bias="Neutral"; sig="No Trade"
    if s2>s1*1.001: bias="Bullish"; sig="Buy CE"
    elif s2<s1*0.999: bias="Bearish"; sig="Buy PE"
    opt=max(10.0,s2*0.01) if sig!="No Trade" else 0.0
    sl,t1,t2=calc_levels(opt)
    return f"[Signal Alert]\nInstrument: {inst}\nSignal: {sig}\nLTP: {opt}\nSL:{sl}|T1:{t1}|T2:{t2}\nBias:{bias}\nTime:{now_ist()}"

def main():
    ANGEL.login()
    send_tg("🟢 Shoeb Signal Bot started")
    while True:
        for inst in INDEX_MAP:
            try:
                msg=price_signal(inst)
                if "No Trade" not in msg:
                    send_tg(msg)
            except Exception as e:
                log.error("loop: %s",e)
        time.sleep(REFRESH_SEC)

if __name__=="__main__":
    main()
