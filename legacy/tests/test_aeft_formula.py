import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
import json
from nasdaq_ai.aeft_formula import ScoredEvent, Kernel, event_memory_strict, dynamic_fusion
from nasdaq_ai.aeft_sec_inventory import inventory

BASE=datetime(2026,10,12,20,tzinfo=timezone.utc)
CLOSES=[BASE+timedelta(days=i) for i in range(6)] # synthetic SIX closures, not an exchange calendar

def event(id,when,score=1, family='news'):
    return ScoredEvent(id,when,when,score,1,1,1,1,family)

class AeftCausalityTests(unittest.TestCase):
    def test_current_available_event(self):
        e=event('one',CLOSES[-1]-timedelta(hours=1))
        self.assertAlmostEqual(event_memory_strict([e],CLOSES,1),1)
    def test_future_rejected(self):
        e=event('future',CLOSES[-1]+timedelta(seconds=1))
        self.assertEqual(event_memory_strict([e],CLOSES,1),0)
    def test_strict_old_boundary(self):
        self.assertEqual(event_memory_strict([event('old',CLOSES[0])],CLOSES,5),0)
    def test_five_buckets(self):
        e=event('oldest', CLOSES[0]+timedelta(minutes=1))
        self.assertAlmostEqual(event_memory_strict([e],CLOSES,3,mode='flat'),1)
        self.assertAlmostEqual(event_memory_strict([e],CLOSES,3,mode='immediate'),Kernel().weight(4,'immediate'))
    def test_reject_naive_timestamp(self):
        with self.assertRaises(ValueError):event('bad',datetime(2026,10,13))
    def test_reject_source_before_publication(self):
        with self.assertRaises(ValueError):ScoredEvent('bad',CLOSES[3],CLOSES[2],1,1,1,1)
    def test_duplicate_rejected(self):
        e=event('same',CLOSES[5]);
        with self.assertRaises(ValueError):event_memory_strict([e,e],CLOSES,1)
    def test_horizons(self):
        with self.assertRaises(ValueError):event_memory_strict([],CLOSES,7)
    def test_unordered_sessions(self):
        with self.assertRaises(ValueError):event_memory_strict([],list(reversed(CLOSES)),1)
    def test_no_future_timestamp_in_buckets(self):
        self.assertEqual(event_memory_strict([event('later',CLOSES[5]+timedelta(hours=2))],CLOSES,1,mode='flat'),0)
    def test_signed_polarity(self):
        t=CLOSES[5]
        e=ScoredEvent('neg',t,t,1,1,1,-.4)
        self.assertAlmostEqual(event_memory_strict([e],CLOSES,1),-.4)
    def test_zero_gate(self):
        x=dynamic_fusion({'market':1,'news':-1},{'market':1,'news':0},{'market':0,'news':0},{})
        self.assertEqual(x['alpha']['news'],0)
    def test_fusion_bounds(self):
        x=dynamic_fusion({'market':1000},{'market':1},{'market':1000},{})
        self.assertTrue(0 < x['p_up'] <= 1)
    def test_missing_not_zero(self):
        with self.assertRaises(ValueError):dynamic_fusion({'market':1,'news':0},{'market':1},{'market':0},{})
    def test_sec_manifest_counts(self):
        with TemporaryDirectory() as d:
            p=Path(d); (p/'normalized'/'sec_8k_candidates').mkdir(parents=True)
            (p/'normalized'/'sec_8k_candidates'/'AAPL.jsonl').write_text(json.dumps({'ticker':'AAPL','filed':'2024-01-01'})+'\n')
            (p/'download_manifest.json').write_text(json.dumps({'records':[{'ticker':'AAPL','artifact':'sec_8k_candidates','records':1}]}))
            x=inventory(p);self.assertEqual(x['event_features_approved'],0)
            self.assertEqual(x['inventory']['sec_8k_candidates']['AAPL']['records'],1)

if __name__=='__main__':unittest.main()
