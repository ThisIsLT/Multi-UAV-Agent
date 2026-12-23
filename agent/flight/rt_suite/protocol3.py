"""Compact ground protocol. No array salvage, no silent substitution of a model choice."""
from refinement import RefinedPilot
class SinglePilot(RefinedPilot):
    def request(self,frame,items,catalog):
        wanted=getattr(self,'wanted',[])
        if wanted:
            items=[a for a in items if set(wanted).intersection(frame['items'][a['j']]['suggest'][:4])]
        _,opts=super().request(frame,items,catalog)
        if wanted:
            catalog='Prioritize requested codes '+','.join(map(str,wanted))+'. Classify the visible vehicle even when it does not match the requested set. '+catalog
        if not opts:
            return ('No valid candidates. Return this JSON object only '
                    '{"key":0,"code":0,"skill":"scan","why":"empty view"}'),opts
        options=[]
        for z in opts:
            options.append('KEY {}, dimensions {} m, allowed codes {}, {}'.format(z['key'],
              'x'.join(map(str,z['dims'])),' or '.join(map(str,z['top'])),'moving' if z['moving'] else 'motion unconfirmed'))
        first=opts[0]
        example='{"key":%d,"code":%d,"skill":"%s","why":"body shape"}'%(first['key'],first['top'][0],'follow' if first['moving'] else 'verify')
        return ('You control one simulated aircraft. Image 1 shows the current view, image 2 the enlarged candidates and image 3 the public vehicle guide. '
            'Select one candidate for review. Prefer moving vehicles. Copy the KEY above the crop. Choose its code from the allowed codes based on body structure. '
            'Use follow for moving vehicles and verify otherwise. Return a single JSON object in English without arrays or extra text. '
            'Example '+example+'. Give one short visible feature for why, at most 12 words.\nGuide '+catalog+'\nLocal candidates\n'+'\n'.join(options)),opts
    def receive_model(self,q,t):
        r=q['parsed']
        if r:
            candidate=next((x for x in q['options'] if x['key']==r.get('key')),None)
            if not q['options']:
                if (r.get('key'),r.get('code'),r.get('skill'))!=(0,0,'scan'):
                    q['status']='invalid_option'
                    return
            elif candidate and r.get('skill')!=('follow' if candidate['moving'] else 'verify'):
                q['status']='invalid_option'
                return
        super().receive_model(q,t)
