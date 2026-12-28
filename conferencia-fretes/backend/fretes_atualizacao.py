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
 return periodos(hoje,unidades,rows)
