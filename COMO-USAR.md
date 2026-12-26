# Como usar

**Dois cliques em `abrir.bat`** abrem a janela do Conselheiro: personagem, gemas, o que caiu, preços, perguntas e ajustes.
O botão **Ligar captura** faz o mesmo que o `ligar.bat` abaixo.

1. Dois cliques em **ligar.bat** (tocam 2 bipes). Faça isso uma vez, antes de jogar.
2. No jogo, mouse em cima do item e **Ctrl+C**. Um bipe = item salvo.
3. Abra o Claude Code nesta pasta e pergunte: **fico com esse?**

Extras

- **F8** com o mouse em cima de um item: copia e mostra o veredito por cima do jogo (app aberto, jogo em Windowed Fullscreen).
- **F9**: print da tela do jogo (baú ou inventário). Bipe mais grave.
- **Ctrl+Alt+F9** ou **parar.bat**: desliga.

Se não tocar o bipe: o programinha está desligado, o jogo não era a janela da frente,
ou o mouse não estava sobre um item.

O programinha só age quando você aperta Ctrl+C, F8 ou F9. A única tecla que ele manda ao jogo é um Ctrl+C a cada aperto de F8
e não guarda o que você digita.

## E se eu vestir isso?

Na aba **O que caiu**, botão **E se eu vestir?** (ou cole o texto de um item do site de troca).
Mostra o que sobe e o que cai na vida, resistências e dano. Não precisa de IA.

- O jogo precisa estar **em inglês** na hora de copiar o item.
- Precisa do Path of Building (PoE2) instalado, com o personagem importado.

## Outra build ou outro personagem

1. No site do guia, clique em **Download Build File** e salve os arquivos na pasta do jogo
   `Documentos\My Games\Path of Exile 2\BuildPlanner` (como você já faz).
2. Diga para o Claude: **"agora estou com o personagem NOME, usando essa build"**.

Guia atualizado pelo autor: baixe de novo, por cima. Não precisa fazer mais nada.
Guia de outro site, sem esse botão: mande o link para o Claude.

## Outras perguntas

- **"como está meu personagem?"** — o que falta para a build e de resistência. O Claude atualiza o personagem
  sozinho no Path of Building (pede para usar a tela por uns segundos).
- **"quanto vale X?"** — moedas, runas, únicos e afins. Item raro: Ctrl+D no Guia do Exilado.

## Falar em vez de digitar

Uma vez só, antes do primeiro uso: abra o PowerShell, rode `claude auth login` e entre com a sua conta.

1. Dois cliques em **ligar.bat**. Espere o terceiro bipe (agudo): a voz está pronta.
2. No jogo, **segure F10**, pergunte, solte. Se for sobre um item, deixe o mouse em cima dele ao apertar.
3. Espere: a resposta é lida em voz alta. Um toque curto no F10 cala a voz.

Só funciona com o jogo na frente. Cada aperto tira um print e manda para o Claude.
O que foi perguntado e respondido fica em `conversas.md`. Se der erro, o motivo fica em `voz.log`.
