"""Periodos financeiros: meses recentes e todos os meses com documentos nao pagos."""
from datetime import date,timedelta
from pathlib import Path
import sys

def periodos(hoje,unidades,pendentes):
 atual=hoje.replace(day=1);anterior=(atual-timedelta(days=1)).replace(day=1)
 meses={str(u):{atual,anterior} for u in unidades}
 for unidade,mes in pendentes:
  if str(unidade) in meses and mes<=hoje:meses[str(unidade)].add(mes.replace(day=1))
 result=[]
 for unidade,lista in meses.items():
  for inicio in lista:
   seguinte=(inicio.replace(day=28)+timedelta(days=4)).replace(day=1)
   result.append((unidade,inicio,min(hoje,seguinte-timedelta(days=1))))
 return sorted(result,key=lambda r:(-r[1].toordinal(),r[0]))

def planejar(hoje,unidades):
 root=Path(__file__).resolve().parents[1]
 sys.path.insert(0,str(root/'Robo Banco/Fabrica Racao'))
 from infra.banco import connection
 with connection(root) as c,c.cursor() as q:
  q.execute('SET LOCAL statement_timeout=30000')
  q.execute("SELECT DISTINCT unidade,date_trunc('month',data)::date FROM controladoria.fretes_painel WHERE status NOT IN ('AG','PG') AND situacao<>'Ausente na última consulta' AND data<=%s",(hoje,))
  rows=q.fetchall()
 import os
 if os.environ.get('FRETES_HISTORICO_FIM_SEMANA')!='1':rows=[]
 plano=periodos(hoje,unidades,rows)
 if os.environ.get('FRETES_HISTORICO_FIM_SEMANA')=='1':plano=[r for r in plano if not periodo_confirmado(*r)]
 return plano


def importar_com_espera():
 """Codigo 2 e arquivo recente em gravacao; nao e falha de dados nem exige novo ERP."""
 import subprocess,time,os
 logpath=Path(r'C:/BI_Granja/Automacao/Controladoria_Fretes_20261204/importacao_fretes.log')
 cmd=[r'C:/BI_Granja/Banco/postgresql_granja/.venv/Scripts/python.exe','-u',r'C:/BI_Granja/Banco/postgresql_granja/importador/importar.py','--pasta','Logistica/Frete']
 for attempt in range(40):
  r=subprocess.run(cmd,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,encoding='utf-8',errors='replace',creationflags=subprocess.CREATE_NO_WINDOW if os.name=='nt' else 0)
  with logpath.open('a',encoding='utf-8') as log:log.write(r.stdout)
  if r.returncode==0:return
  if r.returncode!=2 and 'Outro importador' not in r.stdout:raise RuntimeError('Importacao falhou; consultar '+str(logpath))
  print('Aguardando estabilidade dos arquivos/importador; sem repetir coleta ERP.',flush=True)
  time.sleep(15)
 raise RuntimeError('Importacao aguardando estabilidade por mais de 10 minutos')

def arquivo_reutilizavel(arquivo,agora=None):
 import json,hashlib,time
 arquivo=Path(arquivo);agora=time.time() if agora is None else agora
 if not arquivo.exists() or agora-arquivo.stat().st_mtime>7200:return False
 sidecar=arquivo.parent.parent/'Frete_Cores'/(arquivo.name+'.cores.json')
 if not sidecar.exists():return False
 try:meta=json.loads(sidecar.read_text(encoding='utf-8'))
 except (OSError,ValueError):return False
 return meta.get('sha256')==hashlib.sha256(arquivo.read_bytes()).hexdigest()


def periodo_confirmado(unidade,inicio,fim):
 import json,hashlib
 p=Path(r'C:/BI_Granja/Automacao/Controladoria_Fretes_20261204/historico_concluidos.json')
 records=json.loads(p.read_text(encoding='utf-8')) if p.exists() else {}
 r=records.get('|'.join(map(str,(unidade,inicio,fim))))
 if not r:return False
 f=Path(r['arquivo'])
 return f.exists() and hashlib.sha256(f.read_bytes()).hexdigest()==r['sha256']

def confirmar_periodo(unidade,inicio,fim,arquivo):
 import json,hashlib,os
 if os.environ.get('FRETES_HISTORICO_FIM_SEMANA')!='1':return
 p=Path(r'C:/BI_Granja/Automacao/Controladoria_Fretes_20261204/historico_concluidos.json')
 records=json.loads(p.read_text(encoding='utf-8')) if p.exists() else {}
 records['|'.join(map(str,(unidade,inicio,fim))) ]={'arquivo':str(arquivo),'sha256':hashlib.sha256(Path(arquivo).read_bytes()).hexdigest()}
 t=p.with_suffix('.tmp');t.write_text(json.dumps(records,ensure_ascii=False,indent=2),encoding='utf-8');t.replace(p)
