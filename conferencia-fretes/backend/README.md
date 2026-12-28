# Classificação financeira e cores oficiais — 28/12/2026

PL significa pendente de liberação; LB, liberado para pagamento; PG, pago; AG, agrupado e considerado pago conforme a regra fornecida pelo usuário.

A cor é lida do HTML oficial do mesmo processo que gera o Excel: amarelo explícito `#FFFFCE`, azul da classe oficial `cor1` (`#DBE5F1`, estilo_rel03.css). O destaque da OC usado pela pesquisa do navegador não é considerado: a cor é lida da célula de data.

O Excel não conserva essas cores. `Core/fretes_cor_origem.py` confere as chaves de todas as linhas do HTML contra o Excel e registra a cor por arquivo, SHA-256 e número da linha, em metadados separados. Os dados e o arquivo Excel originais não são modificados. Dados sem correspondência confirmada ficam sem a cor da origem.

A projeção do painel lê `controladoria.fretes_cores_origem`; o amarelo indica pendência de lançamento de CT-e. No azul, a situação segue o status financeiro. A auditoria permanece preservada. O resumo usa as mesmas situações dos filtros e das linhas.

Instalado no coletor `Agrosys_Extractor/Logistica/logistica_frete.py`, no consolidador `C:/BI_Granja/Automacao/Controladoria_Fretes_20261204/atualizar_painel.py` e na API compartilhada `controladoria_fretes.py`. O módulo da API também está preservado em `Banco/postgresql_granja/modulos_persistentes` e no compose.
