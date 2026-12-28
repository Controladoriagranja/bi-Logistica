"""Regras informadas pelo usuario e preservacao de cores do HTML oficial."""
import ast,unittest,importlib.util,re,json
from pathlib import Path
from collections import defaultdict
from decimal import Decimal,InvalidOperation
from datetime import datetime,date
ROOT=Path(__file__).resolve().parents[1]
source=ROOT/'conferencia-fretes/backend/controladoria_fretes.py'
tree=ast.parse(source.read_text(encoding='utf-8'))
names={'UNITS','SITUATIONS','STATUS_DESCRIPTIONS','STATUS_SITUATIONS'}
nodes=[n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name in {'clean','number','identifier','day','unit','span','prepare','classify_freight'} or isinstance(n,ast.Assign) and any(isinstance(x,ast.Name) and x.id in names for x in n.targets)]
scope=dict(defaultdict=defaultdict,date=date,datetime=datetime,Decimal=Decimal,InvalidOperation=InvalidOperation,re=re,json=json)
exec(compile(ast.Module(body=nodes,type_ignores=[]),str(source),'exec'),scope)
spec=importlib.util.spec_from_file_location('cores_frete',ROOT/'conferencia-fretes/backend/fretes_cor_origem.py');cores=importlib.util.module_from_spec(spec);spec.loader.exec_module(cores)
def row(**kwargs):
 r=dict(source='Logistica/Frete/frete_Avenova_28-12-2026_ate_28-12-2026.xlsx',updated='2026-12-28T13:00:00',source_current=True,data='2026-12-28',oc='1',resumo='2',cte='3',titulo='4',nota='5',status='PL',romaneio='6',transportador='7',vencimento=None,pagamento=None,frete_total='100',frete='100');r.update(kwargs);return r
class Rules(unittest.TestCase):
 def test_siglas(self):
  for code,text in [('PL','Pendente de liberação'),('LB','Liberado para pagamento'),('AG','Pago por agrupamento'),('PG','Pago')]:self.assertEqual(scope['prepare']([row(status=code,cor_agrosys='azul')])[0]['situacao'],text)
 def test_amarelo_prevalece_como_fato_da_origem(self):self.assertEqual(scope['prepare']([row(cor_agrosys='amarelo')])[0]['situacao'],'Pendente de lançamento de CT-e')
 def test_sem_cor_nao_inventa(self):self.assertIsNone(scope['prepare']([row()])[0].get('cor_agrosys'))
 def test_historico_preservado(self):self.assertEqual(scope['prepare']([row(status='PG',source_current=False)])[0]['situacao'],'Ausente na última consulta')
 def test_mensal_recente_substitui_diaria_antiga(self):
  antiga=row(data='2026-12-09',source='Logistica/Frete/frete_Avenova_09-12-2026_ate_09-12-2026.xlsx',updated='2026-12-10T12:00:00',status='PL')
  nova=row(data='2026-12-09',source='Logistica/Frete/frete_Avenova_01-12-2026_ate_28-12-2026.xlsx',updated='2026-12-28T12:00:00',status='AG',pagamento='2026-12-18')
  for rows in ([antiga,nova],[nova,antiga]):
   result=scope['prepare'](rows)
   self.assertEqual(len(result),1)
   self.assertEqual(result[0]['situacao'],'Pago por agrupamento')
   self.assertEqual(result[0]['pagamento'],'2026-12-18')
 def test_periodos_incluem_pendencias_antigas_e_virada_de_ano(self):
  spec=importlib.util.spec_from_file_location('atualizacao',ROOT/'conferencia-fretes/backend/fretes_atualizacao.py');m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
  rows=m.periodos(date(2027,1,2),['10','180'],[('10',date(2025,2,1)),('10',date(2025,2,9))])
  self.assertIn(('10',date(2025,2,1),date(2025,2,28)),rows)
  self.assertIn(('180',date(2026,12,1),date(2026,12,31)),rows)
  self.assertIn(('180',date(2027,1,1),date(2027,1,2)),rows)
  self.assertEqual(len(rows),5)
 def test_cor_da_data_nao_do_destaque_da_oc(self):
  values=['28/12/2026','1','Principal','Transportadora','6','2','3','5','4','PL']+['']*16
  html='<table><tr class="cor1">'+''.join('<td'+(' style="background-color:#FFFFCE"'if i==1 else '')+'>'+v+'</td>' for i,v in enumerate(values))+'</tr></table>'
  self.assertEqual(next(iter(cores.parse_html(html).values()))[0],'azul')
  html=html.replace('<td>28/12/2026</td>','<td><p style="background-color:#FFFFCE">28/12/2026</p></td>')
  self.assertEqual(next(iter(cores.parse_html(html).values()))[0],'amarelo')
if __name__=='__main__':unittest.main()
