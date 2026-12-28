"""Cor original do HTML oficial de fretes, vinculada ao SHA e linha do Excel correspondente."""
from pathlib import Path
from collections import defaultdict
from datetime import datetime,date
from decimal import Decimal
import hashlib,json,re,tempfile,shutil

COR_CLASSES={'cor1':'#DBE5F1','cor2':'#FFFFFF'}  # estilo_rel03.css oficial, verificado em 28/12/2026.
def token(value):
 if value is None:return ''
 if isinstance(value,(datetime,date)):return value.strftime('%d/%m/%Y')
 text=' '.join(str(value).split())
 if text in ('-','—','0','0.0','None'):return ''
 if re.fullmatch(r'\d+(?:\.0+)?',text):return str(int(Decimal(text)))
 return text

def row_key(values):return tuple(token(values[i]) for i in (0,1,4,5,6,7,8,9))
def parse_html(text):
 from lxml import html
 doc=html.fromstring(text)
 result={}
 for tr in doc.xpath('//tr[count(td)=26]'):
  cells=tr.findall('td');values=[' '.join(c.itertext()).strip() for c in cells]
  if not re.fullmatch(r'\d{2}/\d{2}/\d{4}',values[0]) or not values[1].isdigit() or not values[5].isdigit():continue
  # Prioridade ao fundo declarado na primeira celula; o amarelo sobrepoe a classe azul.
  style=';'.join([cells[0].get('style','')]+cells[0].xpath('.//*[@style]/@style'))
  match=re.search(r'background(?:-color)?\s*:\s*(#[a-fA-F0-9]{6})',style)
  rgb=match.group(1).upper() if match else next((COR_CLASSES[c] for c in tr.get('class','').split() if c in COR_CLASSES),None)
  cor={'#FFFFCE':'amarelo','#DBE5F1':'azul'}.get(rgb)
  key=row_key(values)
  if key in result and result[key]!=(cor,rgb):raise ValueError('Cores conflitantes para a mesma linha de frete')
  result[key]=(cor,rgb)
 return result

def capture(html_text,excel,processo=None,html_origem=None):
 from openpyxl import load_workbook
 excel=Path(excel)
 with tempfile.TemporaryDirectory(prefix='frete_cor_') as temp:
  local=Path(temp)/excel.name;shutil.copyfile(excel,local);digest=hashlib.sha256(local.read_bytes()).hexdigest()
  source=parse_html(html_text);rows=[];total=0
  book=load_workbook(local,read_only=True,data_only=True)
  try:
   for line,values in enumerate(book.active.values,1):
    if len(values)<10 or not isinstance(values[0],(datetime,date)) or not token(values[1]).isdigit() or not token(values[5]).isdigit():continue
    total+=1;key=row_key(values)
    if key not in source:raise ValueError('HTML e Excel nao representam a mesma exportacao de fretes')
    cor,rgb=source[key]
    if cor:rows.append({'linha':line,'cor':cor,'rgb':rgb})
  finally:book.close()
  if total!=len(source):raise ValueError('Contagem do HTML difere do Excel; cor nao sera presumida')
  if hashlib.sha256(excel.read_bytes()).hexdigest()!=digest:raise ValueError('Excel alterado durante a conferencia de cores')
 folder=excel.parent.parent/'Frete_Cores';folder.mkdir(exist_ok=True)
 output=folder/(excel.name+'.cores.json')
 data={'arquivo':'Logistica/Frete/'+excel.name,'sha256':digest,'processo':processo,'html_origem':str(html_origem or ''),'capturado_em':datetime.now().astimezone().isoformat(),'linhas_dados':total,'cores':rows}
 tmp=output.with_suffix('.tmp');tmp.write_text(json.dumps(data,ensure_ascii=False),encoding='utf-8');tmp.replace(output)
 return {'linhas_dados':total,'cores':len(rows),'arquivo':str(output)}

def importar_cores(cursor,folder):
 from psycopg2.extras import execute_values
 cursor.execute("""CREATE TABLE IF NOT EXISTS controladoria.fretes_cores_origem(
 arquivo text NOT NULL,sha256 text NOT NULL,linha integer NOT NULL,cor text NOT NULL CHECK(cor IN('amarelo','azul')),
 rgb text NOT NULL,html_origem text NOT NULL,processo bigint,capturado_em timestamptz NOT NULL,
 PRIMARY KEY(arquivo,sha256,linha))""")
 from psycopg2 import sql
 cursor.execute("SELECT DISTINCT grantee FROM information_schema.role_table_grants WHERE table_schema='controladoria' AND table_name='fretes_painel' AND privilege_type='SELECT'")
 for role in cursor.fetchall():
  name=role['grantee'] if isinstance(role,dict) else role[0]
  cursor.execute(sql.SQL('GRANT SELECT ON controladoria.fretes_cores_origem TO {}').format(sql.Identifier(name)))
 cursor.execute('SELECT DISTINCT arquivo,sha256 FROM controladoria.fretes_cores_origem')
 existing={(r['arquivo'],r['sha256']) if isinstance(r,dict) else tuple(r) for r in cursor.fetchall()}
 inserted=0
 for path in sorted(Path(folder).glob('*.cores.json')):
  data=json.loads(path.read_text(encoding='utf-8'));key=(data['arquivo'],data['sha256'])
  if key in existing:continue
  if not key[0].startswith('Logistica/Frete/') or not re.fullmatch('[a-f0-9]{64}',key[1]):raise ValueError('Origem de cor invalida')
  values=[]
  for r in data['cores']:
   if r['cor'] not in ('amarelo','azul') or not re.fullmatch('#[A-Fa-f0-9]{6}',r['rgb']) or not isinstance(r['linha'],int):raise ValueError('Cor invalida')
   values.append((*key,r['linha'],r['cor'],r['rgb'],data.get('html_origem',''),data.get('processo'),data['capturado_em']))
  if values:
   execute_values(cursor,'INSERT INTO controladoria.fretes_cores_origem(arquivo,sha256,linha,cor,rgb,html_origem,processo,capturado_em)VALUES %s ON CONFLICT DO NOTHING',values,page_size=1000)
   inserted+=len(values)
 return inserted
