"""Conferência de fretes: leitura da exportação oficial, sem ações de pagamento."""
from collections import defaultdict
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
import json, re
from urllib.request import Request as HttpRequest
from fastapi import APIRouter, Depends, HTTPException, Request
from starlette.concurrency import run_in_threadpool
from comercial_acesso import identity, OPENER, CENTRAL

UNITS={'10':'Ave Nova','111':'Real Alimentos','180':'CD Ribeirão das Neves'}
SITUATIONS=['Pendente de lançamento de CT-e','Pendente de liberação','Liberado para pagamento','Pago por agrupamento','Pago','Cadastro incompleto','Ausente na última consulta','Outros status']
STATUS_DESCRIPTIONS={'AG':'Agrupado — considerado pago','PG':'Pago','PL':'Pendente de liberação','LB':'Liberado para pagamento'}
STATUS_SITUATIONS={'AG':'Pago por agrupamento','PG':'Pago','PL':'Pendente de liberação','LB':'Liberado para pagamento'}
def classify_freight(r):
    # A marca amarela e uma informacao do HTML oficial, nao uma cor deduzida do status.
    if r.get('cor_agrosys')=='amarelo':return 'Pendente de lançamento de CT-e'
    status=clean(r.get('status')).upper()
    if status in STATUS_SITUATIONS:return STATUS_SITUATIONS[status]
    if r.get('cor_agrosys')=='azul':return 'Cadastro incompleto' if not r.get('cte') or not r.get('titulo') else 'Outros status'
    if not r.get('cte'):return 'Pendente de lançamento de CT-e'
    if not r.get('titulo'):return 'Cadastro incompleto'
    return 'Outros status'


def clean(value):
    value=str(value or '').strip()
    return '' if value in {'-','—','0','0.0','nan','None'} else value

def number(value):
    text='' if value is None else str(value).strip()
    if text in {'','-','—','nan','None'}:return None
    try:return float(Decimal(text.replace('.','').replace(',','.')) if ',' in text else Decimal(text))
    except InvalidOperation:return None

def identifier(value):
    value=clean(value)
    if re.fullmatch(r'[0-9]+(?:\.0+)?',value):return str(int(Decimal(value)))
    return value

def day(value):
    try:return date.fromisoformat(str(value)[:10]).isoformat()
    except ValueError:return None

def unit(source):
    source=source.lower()
    if '/frete/frete_avenova' in source:return '10'
    if '/frete/frete_real' in source:return '111'
    if '/frete/frete_cdribeiraodasneves' in source:return '180'
    return ''

def span(source):
    matches=re.findall(r'(\d{2}-\d{2}-\d{4}|\d{4}-\d{2}-\d{2})',source)
    if len(matches)<2:return 9999
    try:
        dates=[datetime.strptime(s,'%Y-%m-%d' if len(s.split('-')[0])==4 else '%d-%m-%Y').date() for s in matches[:2]]
        return abs((dates[1]-dates[0]).days)
    except ValueError:return 9999

def prepare(raw):
    # Escolhe a exportação de menor intervalo e mais recente para cada resumo.
    # Mantém todos os CT-es da mesma exportação; não apaga a evidência do alerta.
    snapshots=defaultdict(list)
    for r in raw:
        r=dict(r);r['unidade']=unit(r['source'])
        if not r['unidade'] or not day(r['data']):continue
        if not clean(r['oc']).isdigit() or not clean(r['resumo']).isdigit():continue
        r['empresa']='01';r['oc']=clean(r['oc']);r['resumo']=clean(r['resumo'])
        key=(r['empresa'],r['unidade'],r['oc'],r['resumo'])
        priority=(-span(r['source']),str(r.get('updated') or ''),r['source'])
        snapshots[key].append((priority,r))
    result=[]
    for group,records in snapshots.items():
        distinct={};priorities={}
        preferred=max(priority for priority,r in records)
        for priority,r in records:
            for k in ('cte','titulo','nota','romaneio'):r[k]=identifier(r[k])
            for k in ('status','transportador'):r[k]=clean(r[k])
            r['status']=r['status'].upper()
            r['data']=day(r['data']);r['vencimento']=day(r['vencimento']);r['pagamento']=day(r['pagamento'])
            r['frete_total']=number(r['frete_total']);r['frete']=number(r['frete'])
            r['status_descricao']=STATUS_DESCRIPTIONS.get(r['status'],'Status não informado' if not r['status'] else 'Status não mapeado')
            r['situacao']=classify_freight(r)
            r['unidade_nome']=UNITS[r['unidade']]
            r['ultima_visualizacao']=str(r.get('updated') or '')
            r['presente']=priority==preferred and r.get('source_current',True)
            if not r['presente']:r['situacao']='Ausente na última consulta'
            key=(r['cte'],r['nota'],r['transportador'],r['romaneio'])
            if key not in priorities or priority>priorities[key]:
                distinct[key]=r;priorities[key]=priority
        # Um conhecimento preenchido posteriormente substitui a versão vazia
        # somente na visão corrente. A versão original permanece na auditoria.
        filled={(r['nota'],r['transportador'],r['romaneio']) for r in distinct.values() if r['cte']}
        distinct={k:r for k,r in distinct.items() if r['cte'] or (r['nota'],r['transportador'],r['romaneio']) not in filled}
        ctes={r['cte'] for r in distinct.values() if r['cte']}
        for r in distinct.values():
            r['ctes_distintos']=len(ctes);r['duplicidade']=len(ctes)>1
            r['grupo']='|'.join(group)
            result.append({k:v for k,v in r.items() if k not in {'source','updated','source_current'}})
    return result

SQL="""WITH latest AS MATERIALIZED (
 SELECT DISTINCT ON(caminho) caminho,id FROM controladoria.fretes_coletas
 ORDER BY caminho,origem_atualizado_em DESC,id DESC
) SELECT d._origem_arquivo source,d._capturado_em updated,
 d._versao_id=l.id source_current,
 k.cor cor_agrosys,k.rgb cor_agrosys_rgb,
 d.c_data_x000d_de_entrega_1 data,d.c_ordem_x000d_de_carga_2 oc,
 d.c_resumo_x000d_de_frete_6 resumo,d.c_conhecimento_7 cte,d.c_titulo_9 titulo,
 d.c_nota_8 nota,d.c_status_10 status,d.c_romaneio_5 romaneio,
 d.c_transportador_4 transportador,d.c_data_x000d_de_vencimento_11 vencimento,
 d.c_data_x000d_de_pagamento_12 pagamento,d.c_frete_total_x000d_r_19 frete_total,
 d.c_frete_x000d_r_16 frete
 FROM controladoria.fretes_auditoria d JOIN latest l ON l.caminho=d._origem_arquivo
 LEFT JOIN controladoria.fretes_cores_origem k ON k.arquivo=d._origem_arquivo AND k.sha256=d._sha256 AND k.linha=d._origem_linha
 WHERE trim(d.c_ordem_x000d_de_carga_2) ~ '^[0-9]+$'
 AND trim(d.c_resumo_x000d_de_frete_6) ~ '^[0-9]+$'
 AND d.c_data_x000d_de_entrega_1 ~ '^[0-9]{4}-[0-9]{2}-[0-9]{2}'"""

async def authorize(request:Request):
    # Mesma sessao e permissao verificadas pela CENTRAL para o painel de Logistica.
    from logistica_html import authorize as authorize_logistica
    await authorize_logistica(request)


def selected(value):return set(filter(None,value.split(',')))

def exportar_fretes_excel(rows,filters,updated):
    from io import BytesIO
    from zoneinfo import ZoneInfo
    from fastapi.responses import Response
    from openpyxl import Workbook
    from openpyxl.cell import WriteOnlyCell
    from openpyxl.styles import Font,PatternFill
    from openpyxl.utils import get_column_letter
    columns=[('data','Carregamento'),('unidade_nome','Unidade'),('oc','Ordem de carga'),('resumo','Resumo de frete'),('transportador','Transportadora'),('romaneio','Romaneio'),('cte','Conhecimento / CT-e'),('nota','Nota'),('titulo','Título'),('status','Status ERP'),('status_descricao','Descrição do status'),('vencimento','Vencimento'),('pagamento','Pagamento'),('frete_total','Frete total'),('situacao','Situação'),('cor_agrosys','Cor original Agrosys'),('ultima_visualizacao','Última identificação'),('duplicidade','Possível duplicidade'),('ctes_distintos','Quantidade de CT-es')]
    book=Workbook(write_only=True);sheet=book.create_sheet('Fretes');sheet.freeze_panes='C2';sheet.sheet_view.showGridLines=False
    for i,(key,label) in enumerate(columns,1):sheet.column_dimensions[get_column_letter(i)].width=42 if key=='transportador' else 31 if key in ('situacao','status_descricao') else 21
    header=[]
    for key,label in columns:
        cell=WriteOnlyCell(sheet,value=label);cell.font=Font(bold=True,color='FFFFFF');cell.fill=PatternFill('solid',fgColor='7A1726');header.append(cell)
    sheet.append(header)
    for row in rows:
        cells=[];rgb={'amarelo':'FFFFCE','azul':'DBE5F1'}.get(row.get('cor_agrosys'))
        for key,label in columns:
            value=row.get(key)
            if key in ('data','vencimento','pagamento'):value=date.fromisoformat(value[:10]) if value else None
            elif key=='duplicidade':value='Sim' if value else 'Não'
            elif key=='status_descricao':value=value or STATUS_DESCRIPTIONS.get(clean(row.get('status')).upper(),'')
            elif key=='cor_agrosys':value={'amarelo':'Amarelo','azul':'Azul'}.get(value,'Não disponível')
            cell=WriteOnlyCell(sheet,value=value)
            if isinstance(value,str):cell.data_type='s'  # Dados da fonte nunca sao formulas.
            if key in ('data','vencimento','pagamento'):cell.number_format='dd/mm/yyyy'
            if key=='frete_total':cell.number_format='"R$" #,##0.00'
            if rgb:cell.fill=PatternFill('solid',fgColor=rgb)
            cells.append(cell)
        sheet.append(cells)
    sheet.auto_filter.ref=f'A1:{get_column_letter(len(columns))}{len(rows)+1}'
    metadata=book.create_sheet('Filtros e referência')
    metadata.append(['Conferência de Fretes','Exportação completa dos filtros selecionados'])
    metadata.append(['Registros exportados',len(rows)])
    metadata.append(['Gerado em (Brasília)',datetime.now(ZoneInfo('America/Sao_Paulo')).strftime('%d/%m/%Y %H:%M:%S')])
    metadata.append(['Última atualização dos dados',str(updated or '')])
    for key,label in [('inicio','Data inicial'),('fim','Data final'),('unidade','Unidades'),('situacao','Situações'),('transportador','Transportadoras'),('q','Pesquisa'),('alerta','Alerta'),('grupo','Grupo selecionado')]:
        a=WriteOnlyCell(metadata,value=label);b=WriteOnlyCell(metadata,value=str(filters.get(key) or 'Todos'));b.data_type='s';metadata.append([a,b])
    metadata.append(['Escopo','Todos os registros correspondentes aos filtros, sem o limite de paginação da tela.'])
    metadata.column_dimensions['A'].width=35;metadata.column_dimensions['B'].width=90
    output=BytesIO();book.save(output)
    return Response(content=output.getvalue(),media_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',headers={'Content-Disposition':'attachment; filename="Conferencia_Fretes.xlsx"','Cache-Control':'no-store','X-Export-Rows':str(len(rows))})


def criar_router_controladoria(banco):
    router=APIRouter(prefix='/api/controladoria',dependencies=[Depends(authorize)],tags=['Controladoria'])
    @router.get('/fretes/historico')
    def historico(grupo:str):
        match=re.fullmatch(r'01\|(10|111|180)\|([0-9]+)\|([0-9]+)',grupo)
        if not match:raise HTTPException(422,'Grupo inválido.')
        u,oc,resumo=match.groups()
        with banco() as c:
            raw=c.execute(SQL+" AND trim(d.c_ordem_x000d_de_carga_2)=%s AND trim(d.c_resumo_x000d_de_frete_6)=%s ORDER BY d._capturado_em DESC,d._versao_id DESC,d._origem_linha",(oc,resumo)).fetchall()
        rows=[]
        for record in raw:
            if unit(record['source'])!=u:continue
            r=dict(record)
            for k in ('cte','titulo','nota','romaneio'):r[k]=identifier(r[k])
            for k in ('data','vencimento','pagamento'):r[k]=day(r[k])
            for k in ('frete','frete_total'):r[k]=number(r[k])
            r.update(oc=oc,resumo=resumo,unidade=u,unidade_nome=UNITS[u],status=clean(r['status']).upper(),status_descricao=STATUS_DESCRIPTIONS.get(clean(r['status']).upper(),'Status não informado'),consulta=r['updated'].isoformat(),situacao='Última exportação' if r['source_current'] else 'Versão histórica',duplicidade=False,ctes_distintos=0)
            rows.append({k:v for k,v in r.items() if k not in {'source','updated','source_current'}})
        return {'ok':True,'total':len(rows),'dados':rows}
    @router.get('/fretes')
    def fretes(inicio:date|None=None,fim:date|None=None,unidade:str='',situacao:str='',alerta:str='',q:str='',grupo:str='',transportador:str='',ordenar:str='data',desc:bool=True,pagina:int=1,tamanho:int=200,exportar:bool=False):
        if inicio and fim and inicio>fim:raise HTTPException(422,'Período inválido.')
        if pagina<1 or not 1<=tamanho<=500:raise HTTPException(422,'Paginação inválida.')
        where=['TRUE'];args=[]
        if inicio:where.append('data>=%s');args.append(inicio)
        if fim:where.append('data<=%s');args.append(fim)
        for key,value in [('unidade',unidade),('situacao',situacao),('transportador',transportador)]:
            if value:where.append(key+'=ANY(%s)');args.append(list(selected(value)))
        if alerta=='duplicidade':where.append('duplicidade')
        if grupo:where.append('grupo=%s');args.append(grupo)
        q=q.strip()
        if q.isascii() and q.isdigit():
            where.append("(oc=%s OR resumo=%s OR cte=%s OR titulo=%s OR nota=%s)")
            args.extend([q]*5)
        elif q:
            where.append("concat_ws(' ',oc,resumo,cte,titulo,nota,transportador) ILIKE %s ESCAPE '~'")
            args.append('%'+q.replace('~','~~').replace('%','~%').replace('_','~_')+'%')
        keys={'data':'data','unidade_nome':"payload->>'unidade_nome'",'oc':'oc','resumo':'resumo','cte':'cte','titulo':'titulo','nota':'nota','status':'status','vencimento':"payload->>'vencimento'",'pagamento':"payload->>'pagamento'",'frete_total':'frete_total','transportador':'transportador','situacao':'situacao','ctes_distintos':"(payload->>'ctes_distintos')::int",'romaneio':"payload->>'romaneio'"}
        if ordenar not in keys:raise HTTPException(422,'Coluna inválida.')
        expression=keys[ordenar]
        if ordenar in {'oc','resumo','cte','titulo','nota','romaneio'}:expression="CASE WHEN "+expression+" ~ '^[0-9]+$' THEN ("+expression+")::numeric END"
        predicate=' AND '.join(where)
        with banco() as c:
            meta=c.execute("SELECT atualizado_em,consolidado_em FROM controladoria.fretes_estado WHERE chave='fretes'").fetchone()
            if not meta:raise HTTPException(503,'A primeira conferência dos fretes está sendo preparada.')
            if exportar:
                all_rows=c.execute('SELECT payload FROM controladoria.fretes_painel WHERE '+predicate+' ORDER BY '+expression+(' DESC' if desc else ' ASC')+' NULLS LAST,grupo,cte,nota',args).fetchall()
                return exportar_fretes_excel([r['payload'] for r in all_rows],{'inicio':inicio,'fim':fim,'unidade':unidade,'situacao':situacao,'transportador':transportador,'q':q,'alerta':alerta,'grupo':grupo},meta['atualizado_em'])
            summary=c.execute("SELECT count(*) total,count(DISTINCT grupo) FILTER(WHERE duplicidade) duplicidades,count(*) FILTER(WHERE duplicidade) registros_alerta,coalesce(sum(frete_total),0) valor FROM controladoria.fretes_painel WHERE "+predicate,args).fetchone()
            counts=c.execute('SELECT situacao,count(*) n FROM controladoria.fretes_painel WHERE '+predicate+' GROUP BY situacao',args).fetchall()
            rows=c.execute('SELECT payload FROM controladoria.fretes_painel WHERE '+predicate+' ORDER BY '+expression+(' DESC' if desc else ' ASC')+' NULLS LAST,grupo,cte,nota LIMIT %s OFFSET %s',[*args,tamanho,(pagina-1)*tamanho]).fetchall()
            carriers=c.execute("SELECT DISTINCT transportador FROM controladoria.fretes_painel WHERE transportador<>'' ORDER BY 1").fetchall()
        total=summary.pop('total');summary['valor']=float(summary['valor'])
        summary.update({s:0 for s in SITUATIONS});summary.update({r['situacao']:r['n'] for r in counts})
        return {'ok':True,'atualizado_em':meta['atualizado_em'].isoformat() if meta['atualizado_em'] else None,'versao_consulta':meta['consolidado_em'].isoformat() if meta['consolidado_em'] else None,'total':total,'mais':pagina*tamanho<total,'dados':[r['payload'] for r in rows],'resumo':summary,'opcoes':{'unidades':UNITS,'situacoes':SITUATIONS,'transportadores':[r['transportador'] for r in carriers]}}
    return router
