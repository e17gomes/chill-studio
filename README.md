# Chill Studio

Aplicativo para Windows que reúne **cortes de vídeo, criação de episódios e agendamento para TikTok e YouTube Shorts**. Você pode transformar um vídeo longo em clipes, organizar os resultados por projeto e preparar publicações para canais diferentes.

O Studio usa React em uma janela Tauri e mantém o processamento de mídia em Python. Arquivos e projetos ficam no computador. A conexão com o Buffer só é necessária para configurar canais e enviar publicações.

**[Baixar para Windows](https://github.com/e17gomes/chill-studio/releases/latest)**

[Instalação](#instalação) · [Módulos](#módulos) · [Cortes](#cortes) · [Criações](#criações) · [Publicação](#publicação) · [Dados e backup](#dados-e-backup) · [Desenvolvimento](#desenvolvimento) · [Solução de problemas](#solução-de-problemas)

## Instalação

### Baixar e instalar

Use Windows 10 ou 11 x64 com WebView2 e o runtime Visual C++ x64. Python já vem incluído.

1. Abra a [última versão](https://github.com/e17gomes/chill-studio/releases/latest) e baixe **ChillStudio-Windows.zip**.
2. Clique com o botão direito no arquivo e escolha **Extrair tudo**. Dentro do ZIP a instalação não funciona.
3. Execute **Instalar.cmd**. O aplicativo não tem assinatura digital, então o Windows pode mostrar um aviso.
4. Em **Ajustes › Recursos**, instale o que for usar. O Studio baixa cada recurso do GitHub e confere a integridade. Comece por Vídeo.

Os instaladores ficam nas releases, fora do Git. Para trabalhar no código, consulte [Desenvolvimento](#desenvolvimento).

### Se o Studio já está instalado

Abra o atalho **Chill Studio** na área de trabalho ou execute **Chill Studio.exe** na pasta da aplicação. Mantenha o executável junto dos arquivos de suporte. O desktop funciona sem abrir um navegador ou iniciar um servidor local.

| Ação | Resultado |
| --- | --- |
| Clicar no X | Oculta a janela e mantém o Studio na bandeja do Windows |
| Escolher **Mostrar** na bandeja | Recupera a janela |
| Escolher **Sair** na bandeja | Encerra o aplicativo |
| Ctrl+B | Recolhe ou expande o menu em janelas largas |
| Alt+1 a Alt+7 | Abre as seções na ordem do menu |

### Instalar a partir de uma cópia local

1. Copie a pasta `Distribuicao/` para o computador de destino. Em `Basico/`, mantenha juntos `Instalar.cmd`, `instalar.ps1` e `Studio.zip`.
2. Execute **Instalar.cmd**. O instalador extrai o conteúdo para `%LOCALAPPDATA%\Programs\ChillStudio`, cria o atalho e abre o aplicativo.
3. Entre em **Ajustes › Recursos** para conferir o que está disponível. Meus vídeos, contas, publicação e planejamento já fazem parte do pacote básico.

O instalador para se a pasta de destino já existir. Antes de atualizar uma instalação, faça um [backup](#dados-e-backup). A distribuição básica não contém contas, credenciais ou projetos pessoais.

> Para instalar a versão leve, escolha `Distribuicao/Basico/`. A pasta `Instalador/` contém o pacote completo legado usado para gerar a distribuição modular.

## Módulos

| Componente | Recursos | Pacote compactado | Espaço extraído |
| --- | --- | ---: | ---: |
| Básico | Desktop, Python, biblioteca, agenda, contas e planejamento | 21,7 MB | 59,5 MB |
| Vídeo | FFmpeg e FFprobe para conversão, montagem e exportação | 186,5 MB | 444,3 MB |
| Cortes | Clipsmith, Whisper base e análise de cenas | 302,2 MB | 576,8 MB |
| Animação e vozes | Godot, Rhubarb e vozes locais do Supertonic | 583,2 MB | 843,8 MB |

Valores aproximados da distribuição Windows x64, em MB decimais. Todos os componentes juntos ocupam cerca de **1,92 GB** antes dos projetos. Reserve espaço adicional para extração, mídia original, renderizações temporárias e cópias da fila.

Cortes e Animação dependem de Vídeo. Se `ffmpeg` e `ffprobe` já estiverem no `PATH` do Windows, o Studio os reutiliza.

### Instalar recursos opcionais

1. Abra **Ajustes › Recursos** e confira os recursos marcados como instalados.
2. O Studio usa a pasta `Modulos` ao lado da pasta `Basico`, quando ela existe na instalação. Sem ela, baixa da release da mesma versão. Se os pacotes mudaram de lugar, informe a pasta que contém os ZIP em **Instalar de outra pasta ou endereço**.
3. Clique em **Instalar** e confirme o espaço necessário. Comece por Vídeo se ele estiver ausente.

```text
Distribuicao/
├── Basico/
│   ├── Instalar.cmd
│   ├── instalar.ps1
│   └── Studio.zip
└── Modulos/
    ├── video.zip
    ├── cortes.zip
    └── animacao.zip
```

Também é possível informar o endereço HTTPS de uma pasta que hospede os pacotes. O Studio compara o SHA-256 de cada ZIP com o manifesto incluído no básico antes da extração. Use os arquivos da mesma distribuição.

## Cortes

Para experimentar sem publicar nada, use um vídeo local curto que você tenha autorização para editar.

1. Escolha um arquivo MP4, MOV, WebM ou MKV. Também é possível fornecer um link compatível do YouTube.
2. Selecione o modo automático ou indique um intervalo manual. Para testar 30 segundos, use início `00:15` e fim `00:45`.
3. Ajuste enquadramento, duração, legendas e tratamento de palavrões.
4. Inicie o processamento e acompanhe em **Meus vídeos**. Quando a miniatura aparecer, abra o projeto e confira o áudio e as legendas.
5. Use **Baixar MP4** para exportar uma cópia em Downloads ou **Preparar publicação** para preparar os rascunhos.

| Opção | Comportamento |
| --- | --- |
| Automático | Solicita de 1 a 10 cortes com duração de 5 a 180 segundos. A quantidade final depende dos trechos encontrados. |
| Manual | Renderiza um intervalo de 2 a 180 segundos. Aceita segundos, `mm:ss` ou `hh:mm:ss`. |
| Transcrição | O Clipsmith usa o Whisper base local em português. A seleção automática de trechos usa heurísticas. |
| Entrada | O transporte local aceita arquivos de até 3 GiB. O limite de publicação é menor. |

A transcrição local funciona em CPU e dispensa chave de API. Links do YouTube dependem da conexão e da disponibilidade do vídeo.

## Criações

No menu, **Criar** reúne **Cortar vídeo**, **Canal dark** e **Episódio animado**, que tem os modos **Com roteiro** e **Diálogo rápido**.

| Fluxo | Quando usar | Como funciona |
| --- | --- | --- |
| Com roteiro | Criar séries com personagens, lugares e cenas próprios | Escreva o roteiro, ajuste o elenco que saiu dele, confira a prévia de cada cena e gere o episódio. Tudo é renderizado no PC. |
| Canal dark | Fazer vídeos narrados, sem apresentador, para um nicho | Escolha o canal, o tema e revise o roteiro. O Studio pesquisa os fatos, busca ou gera as imagens, narra, legenda e compõe a trilha. |
| Diálogo rápido | Produzir animações com duplas prontas | Escolha o visual, a dupla, cenário, vozes e velocidade. Escreva as falas e envie para renderização. |

O **Diálogo rápido** aceita título de até 36 caracteres e roteiro de até 10.000 caracteres com no máximo 100 falas. Separe as falas por linha.

O modo **Com roteiro** segue quatro etapas: Roteiro, Personagens, Cenas e Gerar. As alterações são salvas sozinhas. Ele lê as descrições em português e monta personagens e cenários em desenho 2D, 3D, estilo Roblox ou estilo Minecraft, sem IA nem serviço externo. A série nasce vazia: título, visual, público e elenco saem do roteiro. Aceita até 20 personagens e 100 cenas. Exemplo de roteiro:

```text
Título: A lua sumiu
Estilo: 2D infantil
Personagens:
Mia: gata roxa de óculos amarelos

[Cozinha azul à noite, chuva] Mia entra correndo. Câmera aproxima.
Mia (com medo): Tem alguém lá fora!
[Floresta com vagalumes]
N: Ninguém dormiu naquela noite.
```

Em **Gerar**, a imagem pode ser a animação do Studio, grátis, ou ter a primeira cena ou todas feitas pelo Kling. Nesse caso você usa a sua chave da [fal.ai](https://fal.ai/dashboard/keys), protegida pelo Windows, e paga direto a ela. O Studio mostra o gasto máximo antes, envia uma imagem e a descrição de cada cena e nunca passa desse valor. Se uma cena falhar, fica a animação do Studio.

A abertura é opcional: `Título:`, `Série:`, `Estilo:` e `Personagens:`, com um por linha. Escrever "2D", "3D", "estilo Roblox" ou "estilo Minecraft" em qualquer ponto escolhe o visual, e "Mia, uma gata roxa, entra" também descreve a personagem. O que o roteiro não disser pode ser escolhido na tela.

`[lugar]` troca o cenário, `Nome:` é fala, `N:` é narração e o resto é ação e câmera. Câmera, movimento, emoção e quem aparece também podem ser escolhidos em cada cena. O vocabulário reconhecido fica em [visual.py](backend/criacoes/visual.py); palavras fora dele são ignoradas. A linha **Entendi** da prévia mostra o que foi lido, e **Não sei desenhar** lista o que o palco não tem, também na etapa Gerar.

- **Objetos:** "segura", "entrega", "encaixa" e "morde" mostram uma caixa, na cor escrita na ação.
- **Bichos:** ficam em pé como gente. Escreva "de quatro patas" na aparência para que andem como bichos.
- **Só a voz:** se quem fala não estiver marcado em quem aparece, ou se a ação disser "Mia narrando", só a voz é ouvida.

### Canal dark

São três etapas: **Tema** (assunto, duração e tela), **Roteiro** (texto, capítulos e raio-x) e **Gerar** (voz, imagens e gasto). Você pode voltar a qualquer uma. Trocar de tela não apaga o que está nelas; fechar o Studio apaga, a menos que você use **Salvar roteiro**. Para fazer vários temas de uma vez, marque-os em **Tema** e clique em **Fazer em lote**.

Cada canal é uma **skill**: um JSON com público, tom, estruturas de roteiro, cuidados, cor, voz e trilha. O Studio traz oito e aceita outras, coladas ou criadas pela IA. **Copiar skill** exporta a atual. As suas e o histórico de temas ficam em `dark.json`.

- **Fatos:** vêm do artigo da Wikipédia informado. Artigo com outro título é recusado, para não misturar histórias. As fontes seguem na descrição.
- **Roteiro:** com a chave do Gemini, o Studio sugere temas, escreve e produz em lote. Sem ela, copie o pedido para outra IA e cole a resposta. O pedido troca a estrutura a cada vídeo e lista os títulos já feitos.
- **Retenção:** o pedido traz gancho até 3 s, duas viradas, resposta completa e um final que retoma o começo. O roteiro volta com três ganchos alternativos, a chamada que aparece na tela e o fechamento. O raio-x aponta o que costuma fazer sair do vídeo. Cena marcada como **virada** ganha golpe de som e de imagem.
- **Série:** de 2 ou 3 partes. Cada parte responde o próprio gancho e abre a pergunta da seguinte. Publique na ordem: a tela promete a próxima parte no perfil.
- **Fechamento:** pergunta de opinião ou convite para seguir. O pedido proíbe "comente SIM" e parecidos, que a Meta [rebaixa](https://transparency.meta.com/features/approach-to-ranking/content-distribution-guidelines/engagement-bait/).
- **Imagens:** fotos em domínio público, CC0 ou CC BY dos artigos da Wikipédia, com o Openverse de reserva (poucas buscas por dia sem cadastro). Com a chave do Gemini ou da fal, também imagens geradas, com o gasto estimado antes.
- **Voz:** Gemini, voz online da Microsoft (`edge-tts`, sem garantia de disponibilidade) ou voz local, que exige o módulo Animação e vozes.
- **Trilha:** composta pelo FFmpeg na hora, sem música de terceiros.

Assista antes de publicar: a IA erra, e plataformas podem não monetizar vídeos genéricos ou repetitivos.

### Documentários

Em **Canal dark**, escolha uma duração de 8, 10 ou 12 minutos. A tela passa para 1920 × 1080; a opção em pé continua disponível.

1. **Capítulos:** o roteiro vem dividido, cada um com abertura, desenvolvimento e conclusão. Edite as falas, mude a ordem e clique em **Salvar roteiro** para continuar depois. Gerar exige ao menos 3 cenas por capítulo.
2. **Identidade visual:** estilo, personagens e lugares fixos entram no pedido de cada imagem de IA. Até 3 imagens de referência podem ir junto, com a chave do Gemini.
3. **Animações:** uma cena pode mostrar etapas de um processo ou barras de comparação. Cada item entra quando a fala o cita. **Ver nas duas telas** desenha a versão deitada e em pé.
4. **Conferir cenas:** a narração e as imagens ficam prontas antes da montagem. Compare as cenas lado a lado e refaça uma sem mexer nas outras. Montar não usa IA paga.
5. **Cortes:** no vídeo pronto, o Studio sugere até 5 trechos de 65 a 90 segundos, sem frase cortada nem conteúdo repetido, e avisa quando faltam trechos bons. Mude o começo e o fim pelas frases. Cada corte é remontado em 1080 × 1920, com o recorte no assunto ou a imagem inteira sobre fundo desfocado. O recorte pode ser corrigido em cada cena.
6. **Miniatura:** **Editar capa** abre em 16:9, mostra o tamanho reduzido e exporta em PNG ou JPG. A composição continua editável.

No projeto, **Vídeos**, **Cenas**, **Fazer cortes** e **Gastos** ficam em abas. Os intervalos reais dos capítulos aparecem em **Fazer cortes** e vão para a descrição. Um documentário de 12 minutos levou 45 minutos para ficar pronto com a voz local no PC de teste e ocupou 700 MB. As cenas guardadas ocupam espaço em `projetos/<id>/cenas/`; excluir o projeto libera.

**Gastos:** cada projeto anota serviço, etapa, quantidade, resultado e custo, inclusive tentativas que falharam depois de cobradas. Chamada sem resposta conta como gasto. O limite por vídeo barra a chamada paga seguinte. Os valores vêm da tabela pública de cada serviço, não da sua fatura, e ficam em [gemini.py](backend/dark/gemini.py) e [material.py](backend/dark/material.py).

### Narração pronta

Cada cena usa a voz local do personagem. Em **Usar outra narração**, você pode importar um WAV ou MP3 de até 30 MB e 2 minutos ou gerar a fala com a voz Antônio. O áudio toca com a legenda no tempo do episódio e aceita pausas antes e depois.

A voz Antônio é online: **o texto da fala é enviado à Microsoft**, sempre depois de uma confirmação. Ela usa o [edge-tts](https://github.com/rany2/edge-tts), que não é um serviço oficial e pode parar de funcionar. Em uma cópia do código, instale com `.\.venv\Scripts\python.exe -m pip install edge-tts==7.4.3`. Sem ele, o resto do Studio funciona igual.

### Opções de roteiro

O campo **Roteiro** aceita um roteiro, só a ideia ou a resposta em JSON de outra IA.

- **Transformar em cenas** converte o texto na série, no elenco e nas cenas, sem configurar um provedor.
- **Importar JSON** aparece quando você cola um JSON com a série inteira (elenco, episódios e cenas) ou um episódio. **Copiar gabarito para IA** copia um texto com o formato, os limites e o vocabulário do Studio: cole em qualquer LLM, escreva sua ideia no topo e traga a resposta. O conteúdo sai de [gabarito.py](backend/criacoes/gabarito.py).
- **Escrever com IA** cria as cenas a partir da ideia. Usa o OpenCode e aparece quando o Studio encontra `opencode.exe` no `PATH`. A lista de modelos fica em [diretor.py](backend/criacoes/diretor.py). Disponibilidade e cotas dependem do provedor, que pode recusar o uso gratuito fora do próprio OpenCode.
- **Escrever com Gemini** usa a chave salva em **Canal dark** ou a variável de ambiente `GEMINI_API_KEY`. A geração envia o contexto do roteiro ao serviço e pode consumir a cota da conta.

Depois de mudar o `PATH` ou as variáveis de ambiente, encerre o Studio pela bandeja e abra novamente. Evite incluir informações privadas nos textos enviados a serviços externos.

## Publicação

### Conectar canais

1. Vincule suas redes no [painel de canais do Buffer](https://account.buffer.com/channels).
2. Gere uma chave seguindo o [guia de autenticação do Buffer](https://developers.buffer.com/guides/authentication.html).
3. Abra **Ajustes › Contas**, informe a chave e busque os canais. Para usar mais de uma conta do Buffer, clique em **Adicionar outra conta** e repita com a chave dela.
4. Associe cada combinação de nicho e rede ao canal correto. Confira os destinos de Chill Entretenimento, Clube dos blocos e Novela de frutas antes do primeiro envio.

Cada vídeo é enviado com a chave da conta dona do canal. **Atualizar canais** consulta todas as contas; se uma falhar, os canais dela continuam como estavam. Remover uma conta apaga só a chave, os canais e os vínculos deste PC: o que já está agendado no Buffer continua lá.

Redes aceitas: TikTok, YouTube Shorts, Instagram Reels, Facebook Reels, Threads, X, LinkedIn, Pinterest, Bluesky, Mastodon e Substack. No Pinterest, cada board aparece como um destino. Google Business e Start Page não recebem vídeo pelo Buffer.

### Do rascunho ao agendamento

**Preparar publicação** cria uma cópia do MP4 e rascunhos separados para YouTube, TikTok e as demais redes com canal escolhido no nicho. Essa etapa ainda não envia o vídeo ao Buffer.

Em **Publicar**, cada vídeo é uma linha com o estado em cada rede. Clique para abrir e revise a prévia, canal, título, descrição, hashtags, classificação infantil e indicação de uso de IA. Escolha a data e a hora. Em lote, confira a lista completa de horários e destinos antes de confirmar.

| Regra do Studio | Limite |
| --- | --- |
| Mídia para envio | MP4 de até 100 MB |
| Título | 1 a 100 caracteres |
| Texto | Até 5.000 caracteres, ou menos conforme a rede: X 280, Bluesky 300, Threads, Pinterest e Mastodon 500 |
| Horário | Mais de 2 minutos no futuro, em horário de Brasília, UTC−3 |

**Confirmar o agendamento envia a mídia ao Buffer naquele momento.** Após o aceite, o Buffer executa a publicação no horário escolhido. Você pode fechar o Studio. Confira o resultado final no painel do Buffer.

| Estado | Próxima ação |
| --- | --- |
| Rascunho | Revise e edite o conteúdo. |
| Enviando | Aguarde a resposta e evite repetir o envio. |
| Agendado | O Buffer aceitou o agendamento. Confira lá para alterar ou cancelar. |
| Publicado | Você registrou o envio manual de um vídeo longo. |
| Conferir | A resposta foi inconclusiva. Verifique a fila no Buffer antes de tentar novamente. |
| Falha | Revise a mídia, a configuração e os limites da conta antes de repetir. |

### Vídeo longo, vínculo e desempenho

O Buffer [publica só Shorts no YouTube](https://support.buffer.com/articles/troubleshooting-video-uploads-in-buffer-LK0CldlFNB): em pé e com até cerca de 3 minutos (consulta em dezembro de 2026). Por isso o documentário vira um rascunho **YouTube · vídeo longo**, que nunca é enviado ao Buffer. Baixe o pacote com vídeo, texto e miniatura, programe no YouTube Studio e registre o link e o horário no rascunho.

Cada corte do documentário guarda o vídeo completo de origem. A [API do YouTube](https://developers.google.com/youtube/v3/docs/videos) não tem campo para vídeo relacionado, então a associação é feita no [YouTube Studio](https://support.google.com/youtube/answer/14075157) e fica pendente até você confirmar em **Publicar**.

Em **Desempenho**, registre visualizações, duração média, retenção e conversões de 24 horas e 7 dias. Campo vazio é dado que a rede não informou; zero é zero. **Buscar no Buffer** preenche o que ele tiver, só perto do fim de cada janela, porque ele informa apenas o total do momento. **Comparar documentários e cortes** junta tudo por projeto e rede.

### Publicador por linha de comando

O [publicador independente](backend/publicacao/publicar.py) usa `contas.json`, `BUFFER_API_KEY` e arquivos em `fila/`. Ele tem configuração própria. Use [exemplo.json](exemplos/exemplo.json) como referência de formato. Para simular, execute o comando abaixo na raiz do projeto.

```powershell
.\.venv\Scripts\python.exe -m backend.publicacao.publicar
```

A opção `--agendar` faz **envios reais de todos os itens aprovados**. Revise a simulação, o campo `aprovado`, os canais e horários antes de usá-la. Evite executar dois publicadores sobre a mesma fila simultaneamente.

## Dados e backup

**Meus vídeos** é a tela inicial e separa **Todos**, **Cortes** e **Episódios**. Use a busca e a estrela para encontrar ou fixar projetos. A Lixeira permite restaurar itens e apagar arquivos definitivamente. Para mexer em vários de uma vez, marque as caixas em **Meus vídeos**, **Publicar** ou **Lixeira**. Só o que está marcado e visível na tela é afetado.

- Excluir um vídeo move o MP4 e a legenda associada para a lixeira. Excluir um projeto move a pasta inteira, incluindo a cópia local da fonte quando houver.
- Excluir um rascunho afeta aquele destino. Outra cópia da mídia pode continuar na fila ou na biblioteca.
- Se o vídeo e o projeto foram excluídos separadamente, restaure primeiro o projeto.
- **Apagar de vez** é irreversível. A exclusão local não cancela publicações no Buffer.

| Caminho relativo ao aplicativo | Conteúdo |
| --- | --- |
| `projetos/` | Fontes locais, configurações, estado, logs e resultados em `saida/clips/` |
| `direcao/` | Séries, roteiros e mídia vinculada ao diretor |
| `fila/` e `fila.db` | Cópias para envio, rascunhos e controle de duplicidade por canal e hash |
| `lixeira/` | Itens recuperáveis e metadados de restauração |
| `studio.sqlite3` | Catálogo de projetos e documentos sincronizados com os arquivos locais |
| `canais.json` e `contas.json` | Mapeamentos da interface e configuração do publicador independente |
| `buffer.dpapi` | Chaves das contas do Buffer protegidas pelo Windows para o perfil de origem |
| `gemini.dpapi` | Chave do Gemini protegida pelo Windows para o perfil de origem |
| `dark.json` | Skills próprias e histórico de temas do Canal dark |
| `dark/` | Roteiros salvos, gastos de roteiros ainda sem projeto e prévias de animação |

Para fazer backup, aguarde os trabalhos terminarem, escolha **Sair** na bandeja e copie os diretórios e arquivos da tabela para um local protegido. Preserve os JSONs junto com os bancos. Em outro perfil do Windows, prepare-se para reconectar a conta do Buffer. Favoritos e preferências visuais usam o armazenamento local do WebView2.

Não publique chaves, bancos, mídias pessoais, configurações de contas ou logs com informações privadas no repositório.

## Desenvolvimento

### Arquitetura

```text
React + TypeScript no WebView2
          │ invoke("studio")
          ▼
Tauri 2 / Rust ── janela, bandeja, notificações e acesso à mídia
          │ mensagens JSON por stdin/stdout
          ▼
desktop_worker.py → backend/ ── rotas Flask executadas no próprio processo
          ├── biblioteca, agenda, diretor, módulos e lixeira
          ├── arquivos locais e SQLite
          └── processos de vídeo, transcrição, animação e voz
```

O motor Python inicia sob demanda. A cada 15 segundos o desktop verifica se passaram pelo menos 90 segundos sem chamadas. Quando não há trabalho ou transferência pendente, encerra o motor e o reinicia no próximo acesso. O desktop não depende de Vite ou de um servidor HTTP em execução.

| Código | Responsabilidade |
| --- | --- |
| [frontend/src](frontend/src/) | React, TanStack Router e Query, React Hook Form, Zod, Tailwind e componentes shadcn/ui |
| [frontend/src-tauri/src](frontend/src-tauri/src/) | Janela, integração com Windows e comunicação com o motor |
| [desktop_worker.py](desktop_worker.py) | Entrada fixa que o executável inicia. Mantenha o nome e o lugar |
| [backend/desktop](backend/desktop/) | Transporte, transferências e instalação dos pacotes |
| [backend/studio.py](backend/studio.py), [backend/cortes](backend/cortes/) e [clipsmith](clipsmith/) | Aplicação Flask, projetos, parâmetros e execução dos cortes |
| [backend/criacoes](backend/criacoes/) e [motor](motor/) | Planejamento, montagem, animação e vozes |
| [backend/dark](backend/dark/) | Canal dark: skills, pesquisa, imagens, trilha e montagem |
| [backend/publicacao](backend/publicacao/) | Agenda e envio ao Buffer |
| [backend/biblioteca](backend/biblioteca/) | Catálogo SQLite e lixeira |
| [backend/web](backend/web/) e [legado](legado/) | Modo navegador, interface HTML e renderizador 2D anteriores ao desktop |
| [scripts](scripts/) e [scripts/empacotamento](scripts/empacotamento/) | Compilação, medição, instalador e distribuição |
| [tests](tests/), [docs](docs/) e [exemplos](exemplos/) | Testes, guia do desktop e formato da fila |

Execute os comandos Python na raiz do repositório. Os módulos usam imports absolutos, como `from backend.publicacao import agenda`. A constante `ROOT`, em [backend/\_\_init\_\_.py](backend/__init__.py), aponta para a pasta da aplicação. Dados, `motor/`, `clipsmith/`, `.venv/` e `bin/` continuam nela.

O `.gitignore` bloqueia tudo por padrão. Libere nele cada arquivo novo na raiz ou de tipo ainda não previsto.

### Onde colocar cada mudança

- **Telas** ficam em [frontend/src/features](frontend/src/features/). Cada pasta reúne os componentes, estilos e regras de uma funcionalidade. Por exemplo, o seletor de horário fica em `features/agenda/`.
- **Janela e navegação** usam [app](frontend/src/app/) para os estilos globais e controles da janela. O arquivo [main.tsx](frontend/src/main.tsx) registra as rotas.
- **Componentes compartilhados** ficam em [components](frontend/src/components/). Os componentes do shadcn/ui ficam em `components/ui/`. A comunicação com o desktop e os utilitários comuns ficam em [lib](frontend/src/lib/).
- **Serviços Python** ficam no domínio correspondente em [backend](backend/). Resolva os caminhos de dados a partir de `backend.ROOT`. O Tauri continua chamando `desktop_worker.py` na raiz.
- **Testes, scripts e exemplos** ficam em [tests](tests/), [scripts](scripts/) e [exemplos](exemplos/). Os arquivos de execução locais, credenciais, logs e mídias devem permanecer fora do Git.

Use commits semânticos no formato `tipo(escopo): descrição`, com uma mudança lógica por commit. Exemplos incluem `fix(agenda): validar horário antes do envio` e `refactor(cortes): separar opções de legenda`.

### Compilar no Windows

Abra o PowerShell na raiz do projeto. Use Node.js com npm, Rust para Windows MSVC, ferramentas de compilação Visual C++ e Windows SDK. Os comandos de Python pressupõem que o ambiente local `.venv` já esteja preparado.

```powershell
Push-Location frontend
npm.cmd ci
npm.cmd run check
Pop-Location
.\scripts\build-desktop.ps1 -RebuildWeb -BuildOnly
```

O parâmetro `-RebuildWeb` recompila a interface e a incorpora ao executável. `-BuildOnly` mantém o aplicativo instalado intacto. A saída é `frontend/src-tauri/target/release/chill-studio.exe`. Para atualizar a cópia na raiz, encerre o Studio, preserve o executável anterior e rode o script sem `-BuildOnly`.

### Verificação

```powershell
.\.venv\Scripts\python.exe -m unittest tests.test_transport tests.test_lixeira tests.test_visual tests.test_agenda_variantes tests.test_buffer_contas tests.test_armazenamento tests.test_capas tests.test_entrevista tests.test_legendas_editor tests.test_publication_outcomes tests.test_redes tests.test_revisao tests.test_dark tests.test_documentario
.\.venv\Scripts\python.exe -m tests.test_publicar
.\.venv\Scripts\python.exe -m tests.test_desktop
.\.venv\Scripts\python.exe -m tests.test_diretor
node tests/test_roteiro.mjs
node tests/test_componentes.mjs
.\.venv\Scripts\python.exe -m tests.test_dialog_ui
.\.venv\Scripts\python.exe -m tests.test_biblioteca
.\.venv\Scripts\python.exe -m tests.test_react
.\.venv\Scripts\python.exe -m tests.test_painel
.\.venv\Scripts\python.exe -m tests.test_documentario_ui
.\scripts\test-native.ps1
```

Os testes de interface usam Chrome e Playwright com dados simulados. `test_react` e `test_painel` renderizam um episódio real e levam alguns minutos. Para verificar a janela e a comunicação com o motor, encerre a instância aberta e rode o autoteste na pasta do aplicativo.

```powershell
$teste = Start-Process -FilePath ".\Chill Studio.exe" -ArgumentList "--self-test" -Wait -PassThru
$teste.ExitCode
```

O código de saída esperado é `0`. O autoteste não publica vídeos.

### Gerar a distribuição modular

O fluxo atual usa `Instalador/Studio.zip` como fonte dos componentes do pacote completo. Com esse arquivo disponível e o executável de produção compilado, execute os comandos na ordem abaixo.

```powershell
.\.venv\Scripts\python.exe scripts/empacotamento/split_runtime.py
.\.venv\Scripts\python.exe scripts/empacotamento/package_basic.py
.\.venv\Scripts\python.exe scripts/empacotamento/verify_basic.py
```

O primeiro script separa os módulos e gera o manifesto de integridade. O segundo empacota a aplicação básica e gera `ChillStudio-Windows.zip`, o arquivo de download. Publique-o na release `v<versão>` junto dos três ZIP de `Modulos/`; a versão vem de `tauri.conf.json`. O terceiro testa a extração e as rotas em uma pasta temporária. Para instalar os três módulos no ambiente de teste e verificar as dependências, execute `verify_basic.py --full` com o mesmo Python.

## Solução de problemas

| Sintoma | Verificação |
| --- | --- |
| A janela desapareceu ao clicar no X | Abra o ícone da bandeja e escolha **Mostrar**. |
| O Studio não abre | Confira WebView2, o runtime Visual C++ e a presença de `.venv/Scripts/python.exe`, `desktop_worker.py` e `backend/` na instalação. |
| Pacote incompatível ou incompleto | Confira a origem, o nome do ZIP e se os arquivos pertencem à mesma distribuição. |
| FFmpeg não aparece | Execute `Get-Command ffmpeg, ffprobe` no PowerShell. Reinicie o Studio após alterar o PATH ou instale Vídeo. |
| YouTube retornou HTTP 403 | O download foi recusado. Verifique a disponibilidade do vídeo ou use uma cópia local autorizada. |
| Projeto em Erro ou Sem cortes | Consulte `projetos/<id>/log` e `projetos/<id>/erro`, quando houver. Teste um intervalo manual curto. |
| O canal não aparece em Publicar | Atualize os canais em Contas, confira a chave e revise o vínculo entre nicho e rede. |
| O envio ficou em Conferir | Consulte primeiro o Buffer. Preserve `fila.db` para evitar envio duplicado. |
| O disco continua cheio após excluir vídeos | Revise Lixeira, cópias na fila e exportações em Downloads. Confira também os instaladores e artefatos de compilação. |

## Créditos

O diretório `clipsmith/` inclui uma cópia adaptada dos scripts do [Clipsmith de Mocdew e colaboradores](https://github.com/Mocdew/ai-clipper), baseada na revisão `8aa812e394ca186fd419e68d9a491aca15546577`. Consulte a [licença MIT original](clipsmith/LICENSE). As vozes usam o [Supertonic 3](https://huggingface.co/Supertone/supertonic-3), da Supertone, com modelo sob licença OpenRAIL-M; para preparar uma cópia do código, instale `supertonic==1.2.2` em `motor/voz` e coloque o modelo em `motor/supertonic3`. Os modelos e binários externos têm termos de distribuição próprios.
