# Como atualizar o banco da Inovare Store

Rodar na pasta do repositório (precisa de Python 3):

    python -I tools/extrair_detalhes.py tools/detalhes.json
    python -I tools/extrair_downloads.py tools/downloads.json
    python -I tools/gerar_catalogo.py store/catalogo.json tools/detalhes.json tools/downloads.json

Depois: git add store tools ; git commit ; git push (pela tarefa agendada PushStore no pc1).

- extrair_detalhes.py: posts de jogo do SuperPSX (gênero, modo, trailer, descrição, origem PS4/PS2/PC).
- extrair_downloads.py: páginas de download (versões por CUSA/região, links, idiomas de voz e tela, senha).
- gerar_catalogo.py: junta tudo, completa com a base antiga do GitHub tutw/SuperPSX-PS4 e grava
  store/catalogo.json + store/descricoes.json. Se sair com menos de 1000 jogos, não sobrescreve.
- As 3 rodam devagar de propósito (1 pedido a cada 2–3 s).
