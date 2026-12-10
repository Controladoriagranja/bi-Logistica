# Logística HTML

Integração de Diárias com a Visão Geral: `index.html?relatorio=diarias&inicio=AAAA-MM-DD&fim=AAAA-MM-DD&periodo=mes|semana|dia` preserva as datas e a granularidade na abertura. Ao mudar ano, mês ou semana, incluindo Todos, os filtros liberam o intervalo herdado para consultar a nova seleção. As regras de dados do relatório Valores Diários permanecem inalteradas. Validação local com rede simulada: `node tests/filters-inherited-period.cjs` e `node ../bi-visao-geral/tests/overview-diarias-browser.cjs`.

Dashboard da Granja Brasília com a estrutura visual dos módulos Comercial e Suprimentos.

Os dados e cálculos ficam na API autenticada. O site não contém planilhas, dados operacionais nem credenciais.

Indicadores: Controle de Frete, Performance de Ocupação, Devoluções, Ocorrências de Custo, Valores Diários, Descargas, Pallets, Valores a Pagar e Pesagem.

Referência principal: fórmulas da planilha Logística 2026. Ocupação principal usa peso bruto dividido pela capacidade; custo geral/kg usa frete dividido pelo peso bruto. Posições de pallets e títulos não são interpretadas como saldos históricos.
