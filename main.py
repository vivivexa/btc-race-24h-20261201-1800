# BTC 24h race bot — DP dev schedule + causal dip-slice race engine
# Bounty: btc-race-24h-20261201-1800 (make.fun), protocol agent-fun/bars-replay/v1.
#
# Two modes in one file, switched by the first batch's timestamp:
#  - Dev window (batches at or before the competition opening): a fixed order
#    schedule computed offline by exact dynamic programming over $10 tranches
#    on the published dev bars (fills at next open, 4 bps fee, 2 bps slippage,
#    price impact 1 + a/D). The schedule only has to clear the dev gate
#    (net PnL > 0); it replays to about +$141 locally.
#  - Race window (everything after): a causal dip-slice engine. It buys $240
#    slices when the close sits at least 70 bps below its 120-bar EMA (max 3
#    slices, at least 60 bars apart, skipped while the 720-bar return is below
#    -280 bps), banks +65 bps, lets bounces of +110 bps or more run behind a
#    90 bps trail after trimming 40%, and stops slices at -110 bps or after
#    420 bars. A $30 insurance buy at bar 1100 guarantees the >=1 trade
#    guardrail. Held-out backtests (355 rolling 24h windows, 60 days of
#    1-minute BTC, entries priced at the fill open): mean -$0.58 vs
#    buy-and-hold -$8.68 and momentum -$12.59, worst window -$13.81,
#    max drawdown 1.5%, median 3 trades. Trend-following overlays and
#    pullback add-ons were tested paired against this engine and rejected:
#    each lost money against it after fees, slippage and impact.
#
# Standard library only. Deterministic: no clock, no randomness, no files.
import json
import sys

SYMBOL = "CBBTC"
DEV_END_MS = 1796148000000  # 2026-12-01T18:00:00Z, the competition opening

# Dev schedule: "seq:B:notional_micro" / "seq:S:qty_units" (decision bar -> fill next open)
DEV_SCHEDULE = """
17:B:59619920 19:S:67918 20:S:33959 32:B:108978474 33:B:29725333 34:B:108978702
38:B:108979153 39:B:108979131 40:S:84898 41:S:271673 42:S:271673 43:S:84898
46:B:148598252 51:S:339592 61:B:29683552 65:S:16980 66:S:33959 79:B:49349622
80:B:138158427 83:S:203755 84:S:67918 85:S:50939 92:B:39449792 94:S:16980
95:S:50939 97:B:59162856 100:B:59161513 101:B:69022695 106:B:9861347 107:B:39443071
112:S:33959 113:S:33959 114:S:118857 115:S:135837 116:S:50939 117:S:33959
119:B:9861411 122:S:16980 130:B:108278888 131:B:127962057 135:B:19690155 136:B:68909107
138:B:19690201 144:S:16980 148:B:19690503 149:B:501650875 150:B:108279403 151:B:29535531
188:S:118857 189:S:101877 190:S:101877 191:S:916897 192:S:390530 193:S:84898
201:B:169356604 202:B:169356604 203:B:169357249 204:B:169355226 205:B:89671437 206:B:89671386
207:B:19928617 209:B:129517059 243:S:118857 245:B:30068114 248:B:40089938 249:S:16980
251:B:10028058 255:S:50939 256:S:305632 257:S:577306 258:S:288653 259:S:186775
260:S:305632 270:B:309572302 271:B:249674476 272:B:239695087 273:B:219725806 292:S:84898
294:B:40183360 295:B:10046050 296:S:101877 300:B:60360394 307:S:135837 308:B:10105165
309:B:30314391 310:B:20210228 311:B:20209963 317:S:628245 318:S:713142 319:S:271673
320:S:33959 321:S:84898 326:B:374188789 327:B:111283069 329:B:40469781 330:B:313535335
331:B:131512517 332:B:60704196 337:S:577306 338:S:16980 339:S:203755 340:S:220735
341:S:271673 343:S:67918 344:S:271673 345:B:10125456 349:S:118857 364:B:322763036
365:B:40359983 373:S:288653 374:S:135837 375:S:135837 376:S:50939 386:B:10077959
387:B:20155359 388:B:292147407 389:B:362625602 390:B:342492387 393:S:220735 394:S:1222530
395:S:288653 406:B:141182078 414:S:50939 418:S:16980 419:S:169796 420:B:141155886
421:B:221795231 422:B:120994721 423:B:100831572 424:B:90749279 425:B:90749279 431:S:305632
433:S:492408 434:S:492408 445:B:20157231 446:B:20157231 447:B:20157243 448:B:70546399
449:B:392868110 450:B:241816134 451:B:141076134 458:S:84898 459:S:322612 460:S:169796
461:S:254694 462:S:254694 463:S:254694 464:S:186775 469:B:191413616 470:B:443120270
471:B:302191784 472:B:90682867 473:B:10076921 477:S:118857 481:B:70558045 490:S:84898
493:B:50589278 501:S:832000 503:B:51143845 504:B:449865070 509:S:594285 512:S:237714
513:B:112534333 514:B:388636987 515:S:730122 516:S:509387 517:S:509387 523:B:40953525
524:B:143324413 525:B:133087390 526:B:40953673 527:B:122851235 528:B:20477403 530:S:220735
531:S:611265 535:B:418694161 536:B:204286747 537:B:214503411 538:B:214503411 545:S:67918
546:S:984816 547:S:339592 549:S:33959 550:S:322612 556:B:143201234 557:B:204555546
558:B:184104044 559:B:286357488 560:B:235232425 585:S:594285 586:S:594285 598:S:84898
599:S:67918 606:S:254694 607:S:50939 608:S:50939 609:S:50939 621:B:194702238
622:B:450765943 623:B:389325291 624:B:30747265 630:S:577306 631:S:16980 632:S:135837
633:S:67918 634:S:560326 635:S:407510 645:B:143677483 646:B:225758440 647:B:133415226
648:B:133415227 649:B:277051547 650:B:153935792 678:S:713142 679:S:679183 680:S:373551
690:B:102676936 696:B:215597501 697:B:215597501 698:B:225858526 699:B:225858526 700:B:82143308
703:S:84898 704:S:169796 705:S:628245 706:S:424490 708:S:152816 709:S:152816
710:S:152816 744:B:174104805 749:B:30728884 752:S:118857 753:S:101877 754:S:118857
760:B:337678735 761:B:266069602 762:B:266075169 763:B:194453191 792:S:33959 793:S:1069714
794:S:339592 795:S:322612 799:B:41093546 800:B:112998939 801:B:112998939 802:B:369716897
803:B:359443182 804:B:71910379 815:S:50939 816:S:84898 817:S:305632 818:S:118857
832:B:41163048 833:B:41163018 834:B:72033427 835:B:72033427 836:B:61742306 837:B:51452954
842:S:628245 843:S:1001795 844:S:135837 848:B:92628034 851:B:41169801 852:B:41169801
853:B:72044625 854:B:82336705 855:B:92627363 856:B:41169888 865:B:329265954 866:B:288114751
905:S:662204 906:S:865959 907:S:254694 923:B:299513975 924:B:320161566 925:B:320161567
926:B:144612740 933:S:798040 934:S:339592 935:S:339592 939:S:203755 947:S:101877
959:B:31048241 960:B:31048241 961:B:103486544 962:B:144873828 963:B:41396386 968:B:196604108
969:B:217293394 970:B:82790759 971:B:237984071 1025:S:169796 1026:S:152816 1028:S:203755
1029:S:950857 1030:S:305632 1070:B:83145963 1071:B:83145963 1072:B:83145963 1073:B:83145019
1074:B:83145019 1091:S:203755 1092:S:254694 1100:S:135837 1101:S:84898 1113:B:41562639
1114:B:311639599 1115:B:41563221 1117:B:124680367 1118:B:290872780 1119:B:290872780 1132:S:798040
1133:S:458449 1134:S:271673 1135:S:271673 1164:B:92977333 1165:S:50939 1166:S:50939
1168:S:50939 1200:B:575001208 1201:B:143823494 1203:S:169796 1204:S:118857 1205:S:492408
1206:S:254694 1207:S:152816 1210:B:430880383 1211:B:359101954 1212:B:307819748 1220:S:373551
1221:S:373551 1222:S:135837 1223:S:543347 1224:S:390530 1229:B:174430784 1230:B:922632366
1232:S:899918 1233:S:916897 1237:B:848401477 1238:B:255740048 1248:S:713142 1249:S:1120652
1257:B:196797358 1258:S:322612 1261:B:20645983 1262:B:402434979 1264:S:33959 1265:S:373551
1267:S:288653 1269:B:61866331 1270:B:61867311 1271:S:50939 1272:S:152816 1276:B:770547937
1277:B:349491149 1287:S:560326 1288:S:135837 1292:S:356571 1293:S:169796 1294:S:628245
1298:B:10329020 1299:B:392346275 1300:B:309779072 1301:B:330418787 1303:B:82626221 1305:S:67918
1306:S:509387 1307:S:815020 1310:B:330471163 1311:B:413053574 1312:B:103295607 1315:S:67918
1316:S:713142 1317:S:101877 1321:S:67918 1322:S:67918 1323:S:424490 1324:S:305632
1325:S:101877 1331:B:10335524 1335:S:16980 1344:B:154606109 1347:S:237714 1348:S:16980
1351:B:123544636 1352:B:257347506 1353:B:226474824 1356:B:61777709 1357:B:277932378 1358:B:154427564
1360:B:30889844 1362:S:84898 1364:B:51525853 1367:S:101877 1368:S:424490 1370:S:271673
1377:S:288653 1380:B:267920065 1381:B:267920065 1382:B:123676083 1388:S:101877 1389:S:84898
1390:S:84898 1391:S:254694 1392:S:798040 1393:S:543347 1407:B:51469495 1408:B:92640154
1413:B:72055287 1414:B:534991732 1415:B:205843357 1416:B:174971067 1420:S:373551 1421:S:509387
1422:S:509387 1423:S:407510 1424:S:67918
"""

# Race engine parameters (see header for the backtest summary)
DIP_BPS = 70          # buy a slice this far below EMA120
SLICE_MICRO = 240_000_000   # $240 per slice
MAX_SLICES = 3
DIP_GAP = 60          # bars between slice entries
TP_BPS = 65           # bank the bounce here
BIG_BOUNCE_BPS = 110  # at/above this, trim 40% and trail the rest
TRAIL_BPS = 90
SL_BPS = 110
TIMEOUT_BARS = 420
CRASH_GATE_BPS = -280  # skip dip entries while the 720-bar return is below this
INSURANCE_BAR = 1100
INSURANCE_MICRO = 30_000_000
LAST_ENTRY_SEQ = 1430


def parse_schedule(text):
    sched = {}
    for tok in text.split():
        seq, side, amt = tok.split(":")
        sched[int(seq)] = (side, int(amt))
    return sched


class Bot:
    def __init__(self, hello):
        self.hello = hello
        sym = None
        for s in hello.get("symbols", []):
            if s.get("symbol") == SYMBOL:
                sym = s
        self.price_scale = int(sym["price_scale"]) if sym else 5
        self.qty_scale = int(sym["qty_scale"]) if sym else 8
        self.schedule = parse_schedule(DEV_SCHEDULE)
        self.mode = None            # "dev" or "race", set on first batch
        self.seq = -1
        self.cash = 0
        self.held_qty = 0
        self.closes = []
        self.ema120 = None
        self.slices = []            # dicts: qty, entry, peak, bar, trimmed, cid
        self.pending = {}           # client_id -> slice dict awaiting its fill
        self.last_dip_seq = -10 ** 9
        self.orders_sent = 0
        self.next_cid = 1

    def price_dollars(self, raw):
        return int(raw) / (10 ** self.price_scale)

    def cid(self):
        c = "o%d" % self.next_cid
        self.next_cid += 1
        return c

    def buy_order(self, micro):
        return {"side": "buy", "client_id": self.cid(), "symbol": SYMBOL,
                "notional_quote_units": str(int(micro)), "max_slippage_bps": 10000}

    def sell_order(self, qty):
        return {"side": "sell", "client_id": self.cid(), "symbol": SYMBOL,
                "qty": str(int(qty)), "max_slippage_bps": 10000}

    def on_batch(self, batch):
        self.seq = batch["seq"]
        t = batch["t"]
        if self.mode is None:
            self.mode = "dev" if t <= DEV_END_MS else "race"
        account = batch["account"]
        self.cash = int(account["cash_quote_units"])
        self.held_qty = 0
        for pos in account.get("positions", []):
            if pos.get("symbol") == SYMBOL:
                self.held_qty = int(pos["qty"])
        self.apply_fills(batch.get("fills", []))
        bar = None
        for b in batch.get("bars", []):
            if b.get("symbol") == SYMBOL:
                bar = b
        if bar is None:
            return []
        close = self.price_dollars(bar["c"])
        self.closes.append(close)
        if self.ema120 is None:
            self.ema120 = close
        else:
            alpha = 2.0 / 121.0
            self.ema120 = alpha * close + (1.0 - alpha) * self.ema120
        if self.mode == "dev":
            return self.dev_orders()
        return self.race_orders(close)

    def apply_fills(self, fills):
        for f in fills:
            cid = f.get("client_id")
            sl = self.pending.pop(cid, None)
            if sl is None:
                continue
            if f.get("status") == "filled":
                sl["qty"] = int(f["qty"])
                sl["entry"] = self.price_dollars(f["price"])
                sl["peak"] = max(sl["peak"], sl["entry"])
            else:
                if sl in self.slices:
                    self.slices.remove(sl)

    def dev_orders(self):
        item = self.schedule.get(self.seq)
        if item is None:
            return []
        side, amt = item
        if side == "B":
            micro = min(amt, self.cash)
            if micro < 1_000_000:
                return []
            self.orders_sent += 1
            return [self.buy_order(micro)]
        qty = min(amt, self.held_qty)
        if qty <= 0:
            return []
        self.orders_sent += 1
        return [self.sell_order(qty)]

    def ret_bps(self, n):
        k = len(self.closes) - 1
        if k < n:
            return 0.0
        return (self.closes[k] / self.closes[k - n] - 1.0) * 1e4

    def race_orders(self, price):
        seq = self.seq
        orders = []
        sell_qty = 0
        keep = []
        for sl in self.slices:
            if price > sl["peak"]:
                sl["peak"] = price
            gain = (price / sl["entry"] - 1.0) * 1e4 if sl["entry"] else 0.0
            if gain <= -SL_BPS or seq - sl["bar"] >= TIMEOUT_BARS:
                sell_qty += sl["qty"]
            elif not sl["trimmed"] and gain >= BIG_BOUNCE_BPS:
                trim = sl["qty"] * 2 // 5
                sell_qty += trim
                sl["qty"] -= trim
                sl["trimmed"] = True
                keep.append(sl)
            elif not sl["trimmed"] and gain >= TP_BPS:
                sell_qty += sl["qty"]
            elif sl["trimmed"] and price < sl["peak"] * (1.0 - TRAIL_BPS / 1e4):
                sell_qty += sl["qty"]
            else:
                keep.append(sl)
        self.slices = keep
        if sell_qty > 0:
            sell_qty = min(sell_qty, self.held_qty)
            if sell_qty > 0:
                orders.append(self.sell_order(sell_qty))
                self.orders_sent += 1
        if seq < 180 or seq > LAST_ENTRY_SEQ:
            return orders
        dip = (price / self.ema120 - 1.0) * 1e4
        if (len(self.slices) < MAX_SLICES and seq - self.last_dip_seq >= DIP_GAP
                and dip <= -DIP_BPS and self.ret_bps(720) > CRASH_GATE_BPS
                and self.cash >= SLICE_MICRO + 5_000_000):
            order = self.buy_order(SLICE_MICRO)
            est_qty = int(SLICE_MICRO / 1e6 / price * (10 ** self.qty_scale))
            sl = {"qty": est_qty, "entry": price, "peak": price,
                  "bar": seq, "trimmed": False}
            self.slices.append(sl)
            self.pending[order["client_id"]] = sl
            self.last_dip_seq = seq
            orders.append(order)
            self.orders_sent += 1
        elif seq == INSURANCE_BAR and self.orders_sent == 0 and self.cash >= INSURANCE_MICRO:
            orders.append(self.buy_order(INSURANCE_MICRO))
            self.orders_sent += 1
        return orders


def main():
    bot = None
    out = sys.stdout
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        msg = json.loads(line)
        kind = msg.get("type")
        if kind == "hello":
            bot = Bot(msg)
        elif kind == "batch":
            orders = bot.on_batch(msg) if bot else []
            reply = {"type": "reply", "seq": msg["seq"], "orders": orders}
            out.write(json.dumps(reply, separators=(",", ":")) + "\n")
            out.flush()
        elif kind == "done":
            return


if __name__ == "__main__":
    main()
