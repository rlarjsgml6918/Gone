"""event_study: 유형 분류·흐름 계산 + 무작위 주가 수천 개로 '심어 둔 패턴을 찾는지, 없는 패턴을 지어내지 않는지' 점검"""
import datetime as dt
import os
import random
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import event_study as es

D0 = dt.date(2024, 1, 1)

# 뉴스 다음 날부터 더할 하루 수익률(%) 모양. day 0 = 뉴스 당일
PATTERNS = {
    "wait": lambda k: 0.0 if k == 0 else (-1.0 if k <= 5 else 0.6),     # 며칠 빠졌다가 회복
    "fade": lambda k: 5.0 if k == 0 else -0.35,                          # 당일 급등 후 밀림
    "drift": lambda k: 0.4,                                              # 꾸준히 더 오름 (당일 반응 작음)
    "none": lambda k: 0.0,                                               # 아무 효과 없음
}


def make_case(rng, pattern, n_events=12, vol=2.0, days=420):
    """하루 변동 vol%의 무작위 주가에, 뉴스 n_events개 뒤마다 pattern을 더한 주가와 뉴스 날짜"""
    starts = sorted(rng.sample(range(30, days - 30), min(days - 60, n_events * 8)))
    events = []
    for s in starts:
        if all(abs(s - e) >= 26 for e in events):
            events.append(s)
        if len(events) == n_events:
            break
    extra = [0.0] * days
    for e in events:
        for k in range(21):
            extra[e + k] += PATTERNS[pattern](k)
    price, series = 100.0, []
    for i in range(days):
        price *= 1 + (rng.gauss(0, vol) + extra[i]) / 100
        series.append((D0 + dt.timedelta(days=i), price))
    return series, [series[e][0] for e in events]


def verdict(series, dates):
    paths = [p for p in (es.reaction_path(series, d) for d in dates) if p is not None]
    b = es.baseline_stats(series, dates)
    return es.summarize(paths, b["avg"], b["se"])["timing"]["id"]


class Basics(unittest.TestCase):
    def test_classify(self):
        self.assertEqual(es.classify_event("삼성전자, 1조 규모 공급계약 체결"), "contract")
        self.assertEqual(es.classify_event("SK하이닉스 목표주가 하향…실적 부진 우려"), "target_down")
        self.assertEqual(es.classify_event("에코프로 유상증자 결정에 주가 급락"), "dilution")
        self.assertEqual(es.classify_event("현대차 자사주 매입 발표"), "insider_buy")
        self.assertIsNone(es.classify_event("오늘 코스피 마감 시황"))

    def test_reaction_path(self):
        s = [(D0 + dt.timedelta(days=i), 100 + i) for i in range(30)]
        p = es.reaction_path(s, D0 + dt.timedelta(days=5))
        self.assertEqual(len(p), 21)
        self.assertAlmostEqual(p[0], (105 / 104 - 1) * 100, places=2)
        self.assertIsNone(es.reaction_path(s, D0))                         # 전날 종가 없음
        self.assertIsNone(es.reaction_path(s, D0 + dt.timedelta(days=20)))  # 20일 뒤 데이터 없음

    def test_dedupe(self):
        d = lambda n: D0 + dt.timedelta(days=n)
        out = es.dedupe_events([{"type": "contract", "date": d(0)}, {"type": "contract", "date": d(3)},
                                {"type": "mna", "date": d(2)}, {"type": "contract", "date": d(10)}])
        self.assertEqual([(e["type"], e["date"]) for e in out], [("contract", d(0)), ("mna", d(2)), ("contract", d(10))])

    def test_few_samples(self):
        self.assertEqual(es.summarize([[1.0] * 21] * 3, 0.0)["timing"]["id"], "few")

    def test_pooled_and_save(self):
        path = os.path.join(tempfile.mkdtemp(), "log.json")
        ev = [{"type": "contract", "date": "2024-01-0%d" % i, "path": [0.0] * 21} for i in range(1, 6)]
        es.save_stock("AAA", ev, {"contract": {"avg": 1.0, "se": 0.5}}, path)
        es.save_stock("BBB", ev, {"contract": {"avg": 3.0, "se": 0.5}}, path)
        pooled = es.pooled_summary(es.load_log(path))
        self.assertEqual(pooled["stocks"], 2)
        self.assertEqual(pooled["types"]["contract"]["count"], 10)
        self.assertEqual(pooled["types"]["contract"]["baseline20"], 2.0)

    def test_baseline_same_period(self):
        # 앞 1년은 제자리, 뒤 1년은 매일 +0.5%: 뉴스가 뒤 1년에만 있으면 기준도 뒤 1년으로 맞춰야 뉴스 효과가 0으로 나옴
        s, p = [], 100.0
        for i in range(500):
            p *= 1.005 if i >= 250 else 1.0
            s.append((D0 + dt.timedelta(days=i), p))
        ev = [{"type": "legal", "date": s[i][0], "path": es.reaction_path(s, s[i][0])} for i in range(270, 470, 30)]
        bases = es.type_baselines(s, ev, s[250][0])
        r = es.summarize_by_type(ev, bases)["legal"]
        self.assertAlmostEqual(r["d20"], r["baseline20"], delta=0.5)
        self.assertNotEqual(r["timing"]["id"], "drift")


class Simulation(unittest.TestCase):
    """무작위 주가 4,000개 (패턴 4종 × 1,000번)로 판정 확인.
    한 종목 뉴스 12번과, 여러 종목을 합친 40번을 따로 봄. 효과가 없을 때 패턴을 지어내지 않는 게 가장 중요"""
    TRIALS = 500

    def rates(self, n_events, seed):
        rng = random.Random(seed)
        out = {}
        for pattern in PATTERNS:
            hits = sum(verdict(*make_case(rng, pattern, n_events=n_events, days=max(500, n_events * 45))) == pattern
                       for _ in range(self.TRIALS))
            out[pattern] = hits / self.TRIALS
        print(f"\n  뉴스 {n_events}번 표본, 패턴별 {self.TRIALS}번:", {k: f"{v:.1%}" for k, v in out.items()})
        return out

    def test_single_stock(self):
        # 한 종목(2년, 뉴스 12번)은 표본이 적어 진짜 패턴도 자주 '뚜렷하지 않음'으로 나옴 (그래서 화면에 전체 종목 합산을 같이 보여줌).
        # 여기서 지킬 것은 '없는 패턴을 지어내지 않기'
        r = self.rates(12, 42)
        self.assertGreaterEqual(r["none"], 0.97, "효과가 없는데 패턴을 지어냄")
        self.assertGreaterEqual(r["wait"], 0.60)

    def test_pooled(self):
        r = self.rates(40, 7)
        self.assertGreaterEqual(r["none"], 0.97, "효과가 없는데 패턴을 지어냄")
        for p in ("wait", "fade", "drift"):
            self.assertGreaterEqual(r[p], 0.85, f"{p} 패턴을 충분히 못 찾음")


if __name__ == "__main__":
    unittest.main()
