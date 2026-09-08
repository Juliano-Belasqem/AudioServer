"""Gerador de chamadas rápidas usando a mesma chave ElevenLabs das ofertas."""
import hashlib,json,os,re,urllib.request,urllib.error
from datetime import datetime
from flask import Blueprint,jsonify,request,send_file
from offers import settings as offer_settings

PROJECT_DIR=os.path.dirname(os.path.abspath(__file__))
OUTPUT_DIR=r'C:\Sounds\Chamadas'
DATA_FILE=os.path.join(PROJECT_DIR,'calls.json')
bp=Blueprint('calls',__name__)

def _load():
 try:
  with open(DATA_FILE,'r',encoding='utf-8') as f:return json.load(f)
 except Exception:return {'recent':[]}
def _save(d):
 with open(DATA_FILE,'w',encoding='utf-8') as f:json.dump(d,f,ensure_ascii=False,indent=2)
def _safe(s):return re.sub(r'[^A-Za-z0-9_-]+','-',s).strip('-')[:55] or 'Chamada'
def _cache_key(text,voice):return hashlib.sha256((voice+'\n'+text).encode('utf-8')).hexdigest()[:16]
def _path(key):return os.path.join(OUTPUT_DIR,'Chamada-'+key+'.mp3')
def _record(text,key):
 d=_load();now=datetime.now().isoformat(timespec='seconds');item={'key':key,'text':text,'created_at':now,'sound':'Chamadas/Chamada-'+key}
 d['recent']=[item]+[x for x in d.get('recent',[]) if x.get('key')!=key];d['recent']=d['recent'][:30];_save(d);return item

def generate(text):
 text=str(text or '').strip()
 if not text:return False,'Digite o texto da chamada.',None,False
 key_api=os.environ.get('ELEVENLABS_API_KEY','').strip();cfg=offer_settings();voice=str(cfg.get('voice_id','')).strip()
 if not key_api:return False,'ELEVENLABS_API_KEY não configurada.',None,False
 if not voice:return False,'Configure o Voice ID na tela de Ofertas.',None,False
 key=_cache_key(text,voice);path=_path(key);os.makedirs(OUTPUT_DIR,exist_ok=True)
 if os.path.isfile(path):return True,None,_record(text,key),True
 body={'text':text,'model_id':'eleven_v3','voice_settings':{'stability':float(cfg.get('stability',.5))}}
 req=urllib.request.Request(f'https://api.elevenlabs.io/v1/text-to-speech/{voice}?output_format=mp3_44100_128',data=json.dumps(body).encode(),method='POST',headers={'xi-api-key':key_api,'Content-Type':'application/json','Accept':'audio/mpeg'})
 try:
  with urllib.request.urlopen(req,timeout=90) as r:audio=r.read()
 except urllib.error.HTTPError as e:
  try:msg=e.read().decode('utf-8','replace')[:500]
  except Exception:msg=str(e)
  return False,f'ElevenLabs: {e.code} {msg}',None,False
 except Exception as e:return False,str(e),None,False
 with open(path,'wb') as f:f.write(audio)
 return True,None,_record(text,key),False

@bp.get('/calls')
def calls_get():
 cfg=offer_settings();return jsonify({'recent':_load().get('recent',[]),'voice_id':cfg.get('voice_id',''),'api_key_configured':bool(os.environ.get('ELEVENLABS_API_KEY','').strip())})
@bp.post('/calls/generate')
def calls_generate():
 ok,err,item,cached=generate((request.get_json(silent=True) or {}).get('text'))
 if not ok:return jsonify({'error':err}),409
 return jsonify({'call':item,'cached':cached,'preview_url':'/calls/audio/'+item['key']})
@bp.get('/calls/audio/<key>')
def calls_audio(key):
 if not re.fullmatch(r'[0-9a-f]{16}',key):return jsonify({'error':'Áudio inválido'}),400
 p=_path(key)
 if not os.path.isfile(p):return jsonify({'error':'Áudio não encontrado'}),404
 return send_file(p,mimetype='audio/mpeg',as_attachment=False,max_age=0)
