# Conselheiro de Path of Exile 2

Um assistente para quem joga **Path of Exile 2** e não quer perder tempo estudando o jogo.
Ele roda **só no seu PC** (Windows), numa janela ao lado do jogo, e responde perguntas como:

> *"Fico com esse item?"* · *"O que eu devo comprar agora?"* · *"Quanto vale isso?"* · *"Como está o meu personagem em relação ao guia da build?"*

> ## ⚠️ Leia antes de baixar
> **Este é um projeto amador de testes**, feito por uma pessoa que **não é programadora**, com ajuda de uma IA (Claude).
> Foi pensado para um grupo de amigos e está público só para ser fácil de baixar.
> - **Não há garantia de nada.** Pode ter erro, pode quebrar com uma atualização do jogo, e os números são **estimativas**.
> - **Não é um produto oficial** e não tem ligação com a Grinding Gear Games, nem com o Path of Building, o poe.ninja ou o site de troca.
> - O autor **não promete suporte, prazo ou correções**.
> - Use por sua conta e risco. Se não confia, não baixe: tudo bem.

## O que ele faz

| Recurso | Para que serve |
|---|---|
| **Meu personagem** | Mostra equipamento, vida, escudo, resistências, espírito e o que falta em relação ao guia da build. Avisa quando os dados estão velhos. |
| **O que comprar** | Lista pronta: o que falta, os itens do mercado que mais ajudam (com preço) e as gemas que faltam. Atualiza sozinha quando o personagem muda. |
| **O que caiu** | Aperte **Ctrl+C** num item no jogo e ele aparece aqui. **E se eu vestir?** calcula o efeito na build. **Quanto vale?** estima o preço de itens raros. **Fico com esse?** dá um veredito: FICAR, DESTRUIR, VENDER NO NPC ou VENDER NO MERCADO. |
| **Mercado** | Procura anúncios que melhoram o seu personagem. **Quero comprar** mostra o passo a passo, a moeda a levar e a mensagem para o vendedor, e abre o anúncio direto. |
| **Equipei este** | Depois de vestir um item, um clique atualiza o personagem na tela (estimativa). |
| **Preços** | Consulta de moedas, runas, gemas e únicos pelo poe.ninja. |
| **Atualização** | O app avisa quando sai versão nova e atualiza sozinho. |

A análise com **IA é opcional** (precisa de uma conta Claude). Sem ela, o resto funciona.

## O que ele **não** faz (regras do jogo)
- **Não clica no jogo** e não compra nada por você. A única tecla que manda é um Ctrl+C quando você aperta F8.
- **Não lê a memória do jogo.** Só lê o que você copia com Ctrl+C e o arquivo de log que o jogo mantém.
- Não pede a sua senha do jogo e **não usa o seu login**. Quem negocia e compra é você.
- Nada sai do seu PC além das consultas ao site de troca e ao poe.ninja. Seu personagem, histórico e listas ficam **só no seu computador**.

## O que você precisa
- Windows 10 ou 11
- [Python 3](https://www.python.org/downloads/) instalado (marque **"Add to PATH"**)
- [Path of Building (PoE2)](https://github.com/PathOfBuildingCommunity/PathOfBuilding-PoE2) com o seu personagem importado e salvo
- O jogo em **inglês** na hora de copiar itens (Ctrl+C)

## Como instalar
1. Entre em [**Releases**](../../releases/latest) e baixe o zip **`conselheiro-poe2-AAAA.MM.DD.zip`** (o primeiro da lista; o outro, com "atualizacao" no nome, é só para quem já tem o app).
2. Extraia numa pasta.
3. Leia o `LEIA-ME.txt` e o `GUIA-DO-USUARIO.html` (2 minutos).
4. Dois cliques em **`abrir.bat`**. Na primeira vez, escolha o seu personagem em **Ajustes**.

> Baixe **só pela página de Releases**. O botão verde *Code → Download ZIP* não gera o pacote pronto.

## Atualizações
Quando sair versão nova, o app mostra um aviso amarelo com o botão **Atualizar agora**. Ele só baixa deste repositório e **não mexe** no seu personagem, nas suas listas nem no seu histórico.

## Sua opinião ajuda
Depois de usar uns dias, responda o formulário (leva 2 minutos): [**formulário de feedback**](https://docs.google.com/forms/d/e/1FAIpQLSe3-fLmT9l7kj92rHPj1Cq9Zrks_MiKiFlqLbuLnoejUlGXhg/viewform)

## Dúvidas e problemas
- O `GUIA-DO-USUARIO.html` explica tudo passo a passo. O arquivo `PROMPT-PARA-A-IA.txt` pode ser colado numa IA (Claude, ChatGPT...) para ela te guiar.
- Pode abrir uma *issue* aqui, mas lembre: é um projeto de hobby, sem prazo de resposta.

## Licença
[PolyForm Noncommercial 1.0.0](LICENSE): **uso livre e gratuito para fins não comerciais** (pessoal, hobby, estudo, entre amigos). Uso comercial, como vender o programa ou usá-lo num serviço pago, **não é permitido** sem autorização do autor. Sem nenhuma garantia.

## Créditos e avisos
Dados de preço: [poe.ninja](https://poe.ninja). Cálculos: motor do [Path of Building Community](https://github.com/PathOfBuildingCommunity/PathOfBuilding-PoE2). Imagens e nomes: wiki do jogo e Grinding Gear Games.
*Path of Exile* é marca da Grinding Gear Games. Este projeto é feito por fãs e não é afiliado a eles.
