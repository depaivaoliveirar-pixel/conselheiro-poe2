# Path of Building como ponte (estudado em 21/12/2026)

Programa: `%APPDATA%\Path of Building Community (PoE2)` (código Lua aberto). Builds: `Documents\Path of Building (PoE2)\Builds\*.xml`.

## Acesso à conta
- OAuth oficial da GGG (`Classes/PoEAPI.lua`), permissões de perfil, ligas, personagens e troca. Sem acesso ao baú.
- O login fica em `Settings.xml`. **O nosso app não usa nem lê esse login**: ele é do PoB.
- Toda resposta baixada é gravada em `poe_api_response.json` (pasta do programa). Só a última: pode ser a lista
  de personagens em vez do boneco. Com o boneco: `character.equipment[]` (icon oficial, `socketedItems` = runas),
  `skills[]` (icon das gemas), `passives`. Nomes em inglês.
- Atualizar o boneco ainda exige os cliques no PoB (ver CLAUDE.md).

## Motor de cálculo sem abrir o programa (testado)
`pob_motor/motor.py` (usado pelo botão "E se eu vestir?" do app) carrega `lua51.dll` do próprio PoB. Não grava nada dele.
- Vida, escudo, resistências e espírito iguais aos salvos no arquivo.
- Simula troca de item: `calc({repSlotName="Ring 2", repItem=new("Item"):Item(texto)})`.
- Dano por habilidade (mudando `build.mainSocketGroup`). Cleric, espectro e maldições dão 0.
- Cada comparação abre o motor num processo à parte (4 a 8 s); `comparar_varios` avalia vários itens numa só abertura (usado pelo Mercado).
- Depende de detalhes internos: atualização do PoB pode quebrar.

## Limites
- **Item copiado em português não é entendido** (testado: base não reconhecida).

## Existe no PoB, ainda não testado por fora
Busca no site de troca por peso de atributos (`Classes/TradeQuery*.lua`), ranking de pontos da árvore
(power report), exportar `.build` para o planejador do jogo (`Modules/BuildExportPoE2.lua`),
importar de poe.ninja/pobb.in (`Modules/BuildSiteTools.lua`).
