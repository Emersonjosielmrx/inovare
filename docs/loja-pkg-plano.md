# Inovare Store PKG — plano (17/12/2026)

App dentro do PS4 (fw 14.02, nexHEN/GoldHEN) que mostra só jogos PS4 (e PS2 já convertidos) com download `.pkg`
e instala sem passar pelo PC. Este arquivo diz qual base usar, o que dá e o que não dá para baixar direto, e as etapas.

## 1. Resposta curta

- **Base recomendada: cliente compatível com FPKGi**, começando pelo **FPKGi+ (jw-notes/FPKGiPLUS-PS4)**. Ele já faz
  quase tudo que a dona pediu: baixar para o HD interno ou para o pendrive, continuar download interrompido, apagar o PKG
  depois de instalar e mandar cabeçalho/cookie por servidor. Reserva: **PS4-Store do LightningMods** (C, mais leve, instala
  pelo BGFT e já lê JSON FPKGi).
- **O problema não é o app, são os links.** Nenhum servidor do catálogo é link direto (testado do pc1 hoje, ver item 3).
  Um app que recebe `vikingfile.com/f/...` baixa uma página HTML, não o jogo.
- Por isso o desenho certo é: **o PS4 instala de um servidor HTTP da rede de casa** (um PC baixa o PKG e serve com
  HTTP Range), e o catálogo da loja PKG é gerado a partir desse servidor. Detalhes no item 4.
- **Protótipo: não foi criado nesta rodada.** Motivos no item 6 (o pc1 não tem compilador e o `gh` dele está deslogado).

## 2. Bases avaliadas

| Base | Licença | Linguagem | Como instala | Compila por Actions? | Observação |
|---|---|---|---|---|---|
| **FPKGi+** (jw-notes/FPKGiPLUS-PS4), atualizado 17/12/2026 | GPLv3 | C++, OpenOrbis, clang-18 | Instalador de PKG do GoldHEN (ou automático) | **Não tem workflow** | Destino console ou USB, retomar download, apagar após instalar, `HTTP_HEADERS_BY_HOST`, serviço em segundo plano (`FPKP00002`). Mais completo. |
| **PS4-Store** (LightningMods), 29/11/2026, 370 estrelas | GPLv3 | C, OpenOrbis + libcurl | BGFT (`sceBgftServiceIntDownloadRegisterTaskByStorageEx`) e `unlink` do PKG depois | **Não tem workflow** (só um Dockerfile em `tools/ps4-build`) | Já lê JSON FPKGi como fonte (`source=` em `ui_prefs.txt`), tem `temppath`/`StoreOnUSB` no `settings.ini` e versão desktop SDL para testar no PC. |
| **ItemzFlow** (LightningMods) | GPLv3 | C++ | Gerenciador de jogos | Não | Bom para mover/gerenciar, mas não é loja. A dona já usa. |
| **ORBIT** (SirHumza) | GPLv2 | C++ | BGFT + AppInstUtil | **Sim** (`build-pkg.yml`, gera `ORBIT.pkg`) | Sem estrelas, um autor só, foco em torrent. Fork herda o workflow. |
| **FPKGi-OpenOrbis** (Unrealisedd) | GPLv2 | C++ | BGFT + AppInstUtil | **Sim** | O catálogo dele **exclui IDs CUSA de propósito** (só homebrew). Não serve sem reescrever. |
| **Remote Package Installer** (flatz) | — | — | BGFT via API `POST :12800/api/install` | — | Ideia boa para o painel pelo celular (manda URL e o PS4 instala). Projeto antigo. |
| App próprio do zero (OpenOrbis) | — | — | — | — | Não compensa: BGFT, interface, fontes e rede já estão prontos nos de cima. |

Formato FPKGi (é o que esses apps leem):
```json
{ "DATA": { "http://192.168.0.10:8080/CUSA12345.pkg": {
    "region": "USA", "name": "Nome", "version": "1.00", "release": "11-15-2014",
    "size": 1000000000, "min_fw": null, "cover_url": "https://..." } } }
```
A chave é a **URL direta do .pkg**. O CUSA sai da própria URL quando não vem em `title_id`.

## 3. Servidores: o PS4 consegue baixar direto?

Teste feito do pc1 em 17/12/2026 com o `catalogo.json` atual (2893 jogos; **785 PS4/PS2 têm pelo menos um link marcado `pkg`**):

| Servidor | Links `pkg` no catálogo | Resultado | Dá para o PS4 baixar direto? |
|---|---|---|---|
| VikingFile | 1693 | Página com **captcha Cloudflare Turnstile** antes do botão de download | **Não** |
| FileKeeper | 648 | `302` para `filekeeper.net/download` (página intermediária) | **Não** (precisa de página/formulário) |
| FileDitch (`itsfileditchfiles`) | 61 | `302` para `?fdg=1`, depois página com formulário | **Não** como está |
| DataNodes | 18 | Sem resposta em 25 s | Não |
| 1Fichier, MediaFire, Mega, AkiraBox… | maioria `?`/`rar` | Páginas com espera/captcha, ou arquivo compactado | Não |

Conclusão: **hoje, 0 dos 785 tem link direto.** Não vamos automatizar a passagem por captcha (quebra os termos dos
servidores e é o tipo de coisa que eles bloqueiam em massa). Sobram 3 caminhos honestos:

## 4. Desenho proposto (leve)

```
 [celular/PC]  abre a página do jogo, resolve o captcha, baixa o .pkg  (como a dona já faz hoje)
        │
        ▼
 [PC da casa] pasta "fila-ps4" + servidor HTTP com Range (206)  ──►  gera GAMES.json no formato FPKGi
        │                                                            (nome/capa/CUSA vêm do catalogo.json)
        ▼
 [PS4] FPKGi+ (ou PS4-Store) com a fonte  http://IP-do-PC:porta/GAMES.json
       → baixa pela rede de casa → instala (GoldHEN/BGFT) → apaga o PKG se marcado
```

- **Caminho A (recomendado, sem compilar nada):** servidor de PKG no PC + JSON FPKGi gerado por script. O app já
  existe (FPKGi+ ou PS4-Store); só configuramos a fonte. Projeto parecido: `bruno-gs-dev/ps2-ps4-library`.
- **Caminho B (painel pelo celular):** página no PC (ou no próprio PS4, como o RPI do flatz) onde a dona cola um
  link direto (o link temporário que o navegador recebe depois do captcha) e o PS4 instala. Falta testar se o link
  temporário do VikingFile funciona de outro aparelho (pode ser preso ao IP/cookie).
- **Caminho C (loja PKG sem PC):** só para jogos que estiverem num lugar com link direto e permitido (ex.: um
  servidor da própria dona). Hoje não existe nenhum assim no catálogo.

O que a loja PKG **lista**: do `catalogo.json`, só jogos sem `o` ou com `o = ps2`, versão com arquivo cujo link tem
formato `pkg`. Nada de `rar`/`zip`/`?`. Quem decide se o arquivo está disponível é o servidor da casa (caminho A).

Mover entre HD interno e externo e apagar jogo: já existe no ItemzFlow e no menu do próprio PS4 (armazenamento
estendido). Não precisa ir para o app da loja.

## 5. Etapas pequenas (uma por vez, cada uma com prova)

1. **Script `tools/gerar_fpkgi.py`**: lê `store/catalogo.json` + lista de `.pkg` de uma pasta, gera `GAMES.json` FPKGi.
   Prova: validar o JSON e abrir no PS4-Store desktop (SDL) ou conferir à mão 3 jogos.
2. **Servidor HTTP com Range no PC** (Python `http.server` não faz Range; usar um pequeno servidor com 206).
   Prova: `curl -r 0-15` devolve `206` e os bytes `7F 43 4E 54` (cabeçalho de PKG).
3. **Instalar FPKGi+ no PS4** (release oficial dele) e apontar a fonte para `http://IP:porta/GAMES.json`.
   Prova: um jogo pequeno instala de verdade. **Falta testar no console.**
4. Opção "apagar PKG depois de instalar" e destino USB: ligar no FPKGi+ e conferir no console. **Falta testar no console.**
5. Painel pelo celular (caminho B): só depois do 3 dar certo.
6. Só se faltar algo que nenhum app tem: fork para personalizar (nome "Inovare Store", textos PT-BR, fonte fixa).

## 6. Por que não saiu protótipo compilado agora

- O pc1 não tem compilador do PS4 (sem WSL, Docker ou clang). Só dá para compilar no GitHub Actions.
- FPKGi+ e PS4-Store **não têm workflow**, e o token do `gh` não tem escopo `workflow` (não podemos criar um).
- ORBIT tem workflow, mas fork novo vem com o Actions **desligado** até alguém ligar pela página do repositório.
- O `gh` no pc1 dá **401 (token inválido)** quando chamado pelo ssh. O push só funciona pela tarefa interativa `PushStore`.
- O caminho A não precisa compilar nada. Então o protótipo útil é o script da etapa 1, e não um fork.

Para compilar depois, se precisar: (a) a dona faz `gh auth login` interativo no pc1 com escopo `workflow`, ou
(b) faz o fork pela página do GitHub e liga o Actions nele.

## 7. Observação

Os apps acima são ferramentas genéricas (homebrew). Os jogos do catálogo vêm de terceiros. A loja só deve instalar
o que a dona tem direito de baixar.

## Fontes
- https://github.com/jw-notes/FPKGiPLUS-PS4
- https://github.com/LightningMods/PS4-Store (`Store/src/platform_ps4.c`, `catalog.c`, `net.c`, `tools/ps4-build/Dockerfile`)
- https://github.com/LightningMods/Itemzflow
- https://github.com/SirHumza/ORBIT
- https://github.com/Unrealisedd/FPKGi-OpenOrbis
- https://github.com/ItsJokerZz/FPKGi (formato JSON)
- https://github.com/flatz/ps4_remote_pkg_installer
