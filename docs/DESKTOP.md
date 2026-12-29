# Chill Studio 0.2 para Windows x64

Na instalação existente, abra Chill Studio.exe pelo atalho da área de trabalho. A janela usa WebView2 e o React está no executável. O motor Python se comunica por pipes privados. Não é preciso iniciar servidor nem abrir o navegador.

O X mantém a janela na bandeja. Escolha **Sair** no menu do ícone para encerrar. Espere o processamento terminar antes de atualizar ou mover a pasta.

## Dados

Mantenha a pasta inteira. O catálogo studio.sqlite3 indexa os documentos de contas, séries, roteiros, fila e lixeira. Os arquivos JSON continuam sincronizados para compatibilidade. O histórico de envios fica em fila.db. As chaves do Buffer permanecem protegidas pelo Windows no perfil de origem. Os vídeos e o andamento dos trabalhos ficam em disco. Faça backup com o app fechado. Ao migrar da versão antiga, favoritos, modelo selecionado e presets locais podem precisar de nova seleção.

## Instalação básica

No Windows 10/11 x64 com WebView2 e Visual C++ Redistributable x64, extraia ChillStudio-Windows.zip e execute Instalar.cmd. Mantenha Studio.zip, instalar.ps1 e Instalar.cmd juntos. A instalação usa o perfil do usuário e preserva instalações existentes. No computador de desenvolvimento, use o atalho atual sem reinstalar.

Contas, agenda, biblioteca e planejamento usam o Python incluído. Depois de 90 a 105 segundos sem atividade o Studio pode encerrar o Python e reabri-lo automaticamente no próximo acesso. Trabalhos e transferências pendentes mantêm o motor ativo.

## Módulos opcionais

Em Ajustes, instale apenas o necessário. FFmpeg e FFprobe disponíveis no PATH são reutilizados. Cortes inclui o modelo de transcrição. Animação inclui Godot, Rhubarb e vozes. Ambos requerem as ferramentas de vídeo.

O Studio usa a pasta Modulos ao lado da pasta Basico original ou, sem ela, baixa os pacotes da release da mesma versão no GitHub. Também é possível indicar uma pasta com os ZIP ou a URL HTTPS de uma pasta que sirva os mesmos pacotes. Os arquivos video.zip, cortes.zip e animacao.zip são validados pelo SHA-256 da distribuição. A instalação não inclui projetos, contas pessoais nem credenciais.

## Arquivos de trabalho e limpeza

Em cada projeto, `edicoes`, `capas` e `revisao.json` guardam suas escolhas e nunca são limpos. `cache` só tem prévias, recriadas quando necessário. A limpeza em Ajustes é sempre manual. `importacoes` guarda envios em andamento e é esvaziada ao abrir o Studio.

Para medir importação e modo Entrevista, use scripts/medir_importacao.py e scripts/medir_entrevista.py.

## Desenvolvimento

Execute os comandos na raiz do repositório. Compile com scripts/build-desktop.ps1 -RebuildWeb -BuildOnly. Para gerar a distribuição modular, use scripts/empacotamento/split_runtime.py sobre um pacote offline completo e depois scripts/empacotamento/package_basic.py. O pacote offline legado em Instalador é insumo para o empacotamento. Distribua Distribuicao/Basico e ofereça os arquivos de Distribuicao/Modulos separadamente.
