import unittest
from rules import Rules, Person, settings
from sources import Replay


class EventTests(unittest.TestCase):
    def frame(self,n,zone=None):
        people=[Person(i,(10,10,30,30),.8) for i in range(n)]
        return Rules().step(people,0,100,100,settings(zone,5))

    def test_four_people_normal(self):
        self.assertEqual(self.frame(4)[0],0)

    def test_five_people_crowd(self):
        self.assertEqual(self.frame(5)[0],1)

    def test_empty_frame(self):
        self.assertEqual(self.frame(0), (0,[],[]))

    def test_edge_inclusive_and_concurrent(self):
        code,_,events=self.frame(5,[.2,.2,.5,.5])
        self.assertEqual(code,2)
        self.assertEqual(len(events),6)

    def test_invalid_calibration(self):
        for z in [[0,0,0,0],[0,0,2,2],[0,0,float('nan'),1],[True,0,1,1]]:
            with self.assertRaises(ValueError):
                settings(z,5)
        for n in [True,0,4.5]:
            with self.assertRaises(ValueError):
                settings(None,n)

    def test_priority_debounce_and_rearm(self):
        p=[Person(4,(10,10,20,20),.9)]
        r=Rules()
        def events(t,people):
            return r.step(people,t,100,100,settings([0,0,.5,.5],5))[2]
        self.assertEqual(events(0,p),[(2,4)])
        self.assertFalse(events(.3,p))
        events(.4,[])
        self.assertFalse(events(.7,p))
        events(2,[])
        self.assertEqual(events(2.1,p),[(2,4)])

    def test_scripted_transition_all_events(self):
        src,r,codes=Replay(),Rules(),[]
        while (packet:=src.read()) is not None:
            t,_,people=packet
            _,_,events=r.step(people,t,800,450,settings([.7,.3,.9,.8],5))
            codes.extend((c,round(t,1)) for c,_ in events)
        self.assertEqual([c for c,_ in codes],[1,2,3])
        self.assertEqual(codes[-1],(3,12.4))

    def test_rapid_forward_transition_and_bending_control(self):
        for hip_y, expected in [(115, 3), (82, 0)]:
            r = Rules()
            codes = []
            for t in (0, .1, .2, .3, .4, .5, .6):
                pts = [(0,0,0)]*17
                down = t >= .3
                pts[0] = (50, 114 if down else 17, .9)
                for j in (5,6):
                    pts[j] = (55 if down else 70, 105 if down else 30, .9)
                for j in (11,12):
                    pts[j] = (90 if down else 70, hip_y if down else 75, .9)
                box = (20,75,110,180) if down else (40,5,95,155)
                p = Person(1,box,.9,pts)
                codes.append(r.step([p],t,200,200,settings(None,5))[0])
            self.assertEqual(max(codes),expected)

    def test_body_collapse_bridges_lost_joints(self):
        # Foreshortened torso; shoulder-to-ankle axis and height loss provide evidence.
        r = Rules()
        pts = [(0,0,0)]*17
        for j in (5,6):
            pts[j] = (80,25,.9)
        for j in (11,12):
            pts[j] = (80,75,.9)
        p = Person(2,(55,5,110,155),.9,pts)
        r.step([p],0,200,200,settings(None,5))
        for j in (5,6):
            pts[j] = (60,108,.9)
        for j in (11,12):
            pts[j] = (64,133,.9)
        for j in (15,16):
            pts[j] = (158,135,.9)
        p.box=(50,92,175,155)
        self.assertEqual(r.step([p],.6,200,200,settings(None,5))[0],0)
        p.points=()
        self.assertEqual(r.step([p],1.0,200,200,settings(None,5))[0],3)

    def test_already_prone(self):
        src,r=Replay(),Rules()
        src.index=130
        for _ in range(20):
            t,_,p=src.read()
            self.assertEqual(r.step(p,t,800,450,settings(None,5))[0],0)

    def test_id_change_and_missing_pose(self):
        for mode in ["lost_id","missing","gap"]:
            src,r=Replay(),Rules()
            src.index=113
            for _ in range(25):
                t,_,p=src.read()
                if t>=12:
                    if mode=="lost_id":
                        p[0].track=9
                    elif mode=="missing":
                        p[0].points=()
                    else:
                        t+=2
                self.assertNotEqual(r.step(p,t,800,450,settings(None,5))[0],3)

if __name__=="__main__":
    unittest.main()
