import sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'tools'))
from build_card_stats import empty,add_delivery
class DeliveryStats(unittest.TestCase):
 def test_running_fours_and_sixes_are_not_boundaries(self):
  record=empty()
  for runs in (4,6):add_delivery(record,dict(runs=dict(batter=runs,total=runs,non_boundary=True)),bat=True)
  self.assertEqual((record['runs'],record['balls'],record['fours'],record['sixes']),(10,2,0,0))
 def test_extras_and_credited_wickets(self):
  batting=empty();bowling=empty()
  deliveries=[
   dict(runs=dict(batter=0,total=2),extras=dict(wides=2)),
   dict(runs=dict(batter=4,total=5),extras=dict(noballs=1)),
   dict(runs=dict(batter=0,total=4),extras=dict(legbyes=4)),
   dict(runs=dict(batter=0,total=5),extras=dict(penalty=5)),
   dict(runs=dict(batter=0,total=0),wickets=[dict(kind='run out')]),
   dict(runs=dict(batter=0,total=0),wickets=[dict(kind='caught')]),
  ]
  for d in deliveries:add_delivery(batting,d,bat=True);add_delivery(bowling,d,bowl=True)
  self.assertEqual((batting['runs'],batting['balls'],batting['fours']),(4,5,1))
  self.assertEqual((bowling['conceded'],bowling['bowl_balls'],bowling['wkts']),(7,4,1))
if __name__=='__main__':unittest.main()
