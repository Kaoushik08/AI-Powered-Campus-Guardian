"""Combine anonymous local detection observations with independent fall cues."""

def iou(a, b):
    intersection = max(0, min(a[2],b[2])-max(a[0],b[0])) * max(0,min(a[3],b[3])-max(a[1],b[1]))
    union = (a[2]-a[0])*(a[3]-a[1]) + (b[2]-b[0])*(b[3]-b[1]) - intersection
    return intersection/union if union>0 else 0.0


def match_boxes(left, right, threshold=.4):
    """Greedy one-to-one overlap matching within a single frame only."""
    candidates = []
    for i,a in enumerate(left):
        for j,b in enumerate(right):
            score = iou(a.box,b.box)
            if score >= threshold:
                candidates.append((score,i,j))
    matched, used = {}, set()
    for _,i,j in sorted(candidates, reverse=True):
        if i not in matched and j not in used:
            matched[i] = j
            used.add(j)
    return matched


def in_zone(p, width, height, config):
    z = config['zone']
    if z is None:
        return False
    x1,y1,x2,y2 = p.box
    x,y = (x1+x2)/(2*width), (y1+y2)/(2*height)
    return z[0]<=x<=z[2] and z[1]<=y<=z[3]


def tag(track, prefix):
    return f'{prefix}-{track}' if track is not None else None


def view(p, label, zone, prefix=None, pose=None, fall_track=None):
    points = (pose if pose is not None else p).points
    return dict(box=p.box, track=tag(p.track,prefix) if prefix else p.track,
                score=round(p.confidence,2), label=label, zone=zone,
                points=[(*points[i][:2],points[i][2]) for i in (5,6,11,12) if len(points)>i],
                fall_track=fall_track)


def combine(rules, pose_rules, people, detectors, t, width, height, config, count):
    """Keep the existing pose fall state independent of detector track IDs."""
    if detectors is None:
        event, labels, new = rules.step(people,t,width,height,config,crowd_count=count)
        return event, [view(p,l,in_zone(p,width,height,config)) for p,l in zip(people,labels)], new

    # Detector IDs support the test zone; the pose stream still owns fall state.
    confirmed = [p for p in detectors if p.track is not None]
    event, labels, new = rules.step(confirmed,t,width,height,config,crowd_count=count)
    confirmed_labels = iter(labels)
    labels = [next(confirmed_labels) if p.track is not None else 0 for p in detectors]
    pose_event, pose_labels, pose_new = pose_rules.step(people,t,width,height,
        dict(zone=None,limit=config['limit']),crowd_count=0)
    matches = match_boxes(detectors,people)
    matched_poses = set(matches.values())
    overlay = []
    for i,(p,label) in enumerate(zip(detectors,labels)):
        j=matches.get(i)
        pose=people[j] if j is not None else None
        fall=j is not None and pose_labels[j]==3
        overlay.append(view(p,3 if fall else label,p.track is not None and in_zone(p,width,height,config),
                            'D',pose,tag(pose.track,'P') if fall else None))
    # A possible fall remains visible even if the detector misses that person.
    for j,(p,label) in enumerate(zip(people,pose_labels)):
        if label==3 and j not in matched_poses:
            overlay.append(view(p,3,False,'P'))
    alerts=[(code,tag(track,'D')) for code,track in new if code in (1,2)]
    alerts.extend((code,tag(track,'P')) for code,track in pose_new if code==3)
    return max(event,pose_event),overlay,sorted(alerts,key=lambda a:(a[0],a[1] or ''))
