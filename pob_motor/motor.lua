-- Carrega o motor do Path of Building sem abrir o programa e compara um item (ver PATH-OF-BUILDING.md).
local POB, USER, BUILD, TEXTO = ...
package.path = POB.."/lua/?.lua;"..POB.."/lua/?/init.lua;"..package.path
package.cpath = POB.."/?.dll;"..package.cpath
local nop = function() end
for _, n in ipairs{"RenderInit","SetClearColor","SetDrawLayer","SetViewport","SetDrawColor","DrawImage","DrawImageQuad","DrawString","Copy","MakeDir","RemoveDir","SetWorkDir","TakeScreenshot","SetWindowTitle","ConClear","ConExecute","ConPrintTable","Exit","Restart","SpawnProcess","OpenURL","SetProfiling","SetForeground"} do _G[n] = nop end
function GetScreenSize() return 1920, 1080 end
function GetScreenScale() return 1 end
function GetVirtualScreenSize() return 1920, 1080 end
function GetDPIScaleOverridePercent() return 0 end
SetDPIScaleOverridePercent = nop
function DrawStringWidth() return 1 end
function DrawStringCursorIndex() return 0 end
function StripEscapes(s) return (s:gsub("%^%d",""):gsub("%^x%x%x%x%x%x%x","")) end
function GetAsyncCount() return 0 end
function GetTime() return os.clock()*1000 end
function GetCursorPos() return 0, 0 end
function IsKeyDown() return false end
function Paste() return "" end
function Deflate() return "" end
function Inflate() return "" end
function GetScriptPath() return POB end
function GetRuntimePath() return POB end
function GetUserPath() return USER end
function GetWorkDir() return POB end
function ConPrintf() end
function LaunchSubScript() return nil end
function NewFileSearch() return nil end
function GetSubScript() return nil end
function IsSubScriptRunning() return false end
function AbortSubScript() end
function NewImageHandle() return { Load = nop, Unload = nop, IsValid = function() return false end, IsLoading = function() return false end, SetLoadingPriority = nop, ImageSize = function() return 1, 1 end } end
function NewArtHandle() return NewImageHandle() end
function LoadModule(name, ...)
  if not name:match("%.lua$") then name = name..".lua" end
  local f, e = loadfile(POB.."/"..name); if not f then error(e) end
  return f(...)
end
function PLoadModule(name, ...) return PCall(LoadModule, name, ...) end
function PCall(f, ...)
  local r = { pcall(f, ...) }
  if r[1] then table.remove(r, 1); return nil, unpack(r) end
  return r[2]
end
arg = {}; APP_NAME = "Path of Building (PoE2)"
launch = { startTime = 0, devMode = false, installedMode = true, versionNumber = "?", versionBranch = "?", versionPlatform = "?", subScripts = {},
  ShowErrMsg = function(_, fmt, ...) error(string.format(fmt, ...)) end, ShowPrompt = nop, DownloadPage = function() error("rede desligada no teste") end,
  RegisterSubScript = nop, CheckForUpdate = nop }
main = LoadModule("Modules/Main")
main:Init()
assert(not main.promptMsg, main.promptMsg)
local fh = assert(io.open(BUILD)); local xml = fh:read("*a"); fh:close()
main:SetMode("BUILD", false, "teste", xml)
main:OnFrame()
local build = main.modes["BUILD"]
local dkjson = require("dkjson")

local TIPOS = { Ring = { "Ring 1", "Ring 2" }, Amulet = { "Amulet" }, Belt = { "Belt" }, Helmet = { "Helmet" },
  Gloves = { "Gloves" }, Boots = { "Boots" }, ["Body Armour"] = { "Body Armour" }, Focus = { "Weapon 2" }, Shield = { "Weapon 2" }, Quiver = { "Weapon 2" } }

for _, g in ipairs(build.skillsTab.socketGroupList) do g.includeInFullDPS = true end
build.buildFlag = true; main:OnFrame()
local calc = build.calcsTab:GetMiscCalculator()
local function numeros(o)
  return { vida = o.Life or 0, escudo = o.EnergyShield or 0, mana = o.Mana or 0,
    fogo = o.FireResistTotal or o.FireResist or 0, gelo = o.ColdResistTotal or o.ColdResist or 0,
    raio = o.LightningResistTotal or o.LightningResist or 0, caos = o.ChaosResistTotal or o.ChaosResist or 0,
    espirito = o.SpiritUnreserved or 0, armadura = o.Armour or 0, evasao = o.Evasion or 0, dano = o.FullDPS or 0,
    faltaStr = math.max(0, (o.ReqStr or 0) - (o.Str or 0)), faltaDex = math.max(0, (o.ReqDex or 0) - (o.Dex or 0)),
    faltaInt = math.max(0, (o.ReqInt or 0) - (o.Int or 0)) }
end
local antes = numeros(calc({}, true))

local function avaliar(texto)
  local item = new("Item"):Item(texto)
  if not item.base then return { erro = "base" } end
  item:BuildModList()
  local lugares = TIPOS[item.type] or ((item.base.weapon or item.type == "Wand" or item.type == "Sceptre" or item.type == "Staff") and { "Weapon 1" })
  if not lugares then return { erro = "tipo" } end
  local ignoradas = {}  -- linhas que o PoB não soube calcular
  for _, lista in ipairs({ item.enchantModLines, item.runeModLines, item.implicitModLines, item.explicitModLines }) do
    for _, l in ipairs(lista or {}) do if l.extra then ignoradas[#ignoradas+1] = l.line end end
  end
  local trocas = {}
  for _, lugar in ipairs(lugares) do
    local slot = build.itemsTab.slots[lugar]
    local atual = slot and build.itemsTab.items[slot.selItemId]
    trocas[#trocas+1] = { lugar = lugar, sai = atual and atual.name or "", depois = numeros(calc({ repSlotName = lugar, repItem = item }, true)) }
  end
  return { nome = item.name, nivel = item.requirements.level or 0, antes = antes, trocas = trocas, ignoradas = ignoradas }
end

-- pares: "@@PARES@@" + itens separados por @@ITEM@@. Veste os dois ao mesmo tempo (cada um em um lugar) e devolve os números.
local function lugaresDe(item)
  return TIPOS[item.type] or ((item.base.weapon or item.type == "Wand" or item.type == "Sceptre" or item.type == "Staff") and { "Weapon 1" }) or {}
end
local function pares(textos, so1)
  local itens = {}
  for i, t in ipairs(textos) do
    local ok, item = pcall(function() local it = new("Item"):Item(t); if not it.base then error("base") end; it:BuildModList(); return it end)
    itens[i] = ok and item or false
  end
  local saida = {}
  for i = 1, #itens do for j = i + 1, #itens do
    if so1 and i > 1 then break end
    local a, b = itens[i], itens[j]
    local r = { a = i - 1, b = j - 1 }
    if a and b then
      local la, lb
      for _, x in ipairs(lugaresDe(a)) do for _, y in ipairs(lugaresDe(b)) do
        if not la and x ~= y then la, lb = x, y end
      end end
      if la then
        r.so_b = numeros(calc({ repSlotName = lb, repItem = b }, true))
        local slotA = build.itemsTab.slots[la]
        local antigo = slotA.selItemId
        build.itemsTab:AddItem(a, true)
        slotA:SetSelItemId(a.id)
        build.buildFlag = true; main:OnFrame()
        local c2 = build.calcsTab:GetMiscCalculator()
        r.lugares = { la, lb }
        r.depois = numeros(c2({ repSlotName = lb, repItem = b }, true))
        slotA:SetSelItemId(antigo)
        build.itemsTab.items[a.id] = nil
        build.buildFlag = true; main:OnFrame()
        -- itemOrderList: tira o item temporário
        for k = #build.itemsTab.itemOrderList, 1, -1 do if build.itemsTab.itemOrderList[k] == a.id then table.remove(build.itemsTab.itemOrderList, k) end end
        a.id = nil
      else r.erro = "mesmo lugar" end
    else r.erro = "item" end
    saida[#saida+1] = r
  end end
  return dkjson.encode({ antes = antes, pares = saida })
end
if TEXTO:sub(1, 9) == "@@PARES@@" or TEXTO:sub(1, 10) == "@@PARES1@@" then
  local so1 = TEXTO:sub(1, 10) == "@@PARES1@@"
  local lista, pos = {}, 1
  local corpo = TEXTO:sub(so1 and 11 or 10)
  local SEP = "\n@@ITEM@@\n"
  while true do
    local x, y = corpo:find(SEP, pos, true)
    lista[#lista+1] = corpo:sub(pos, x and x - 1 or #corpo)
    if not x then break end
    pos = y + 1
  end
  return pares(lista, so1)
end

-- só os números da build como está (sem item novo)
if TEXTO == "@@BASE@@" then return dkjson.encode({ antes = antes }) end

-- vários itens de uma vez: separados por uma linha com @@ITEM@@
local SEPARADOR = "\n@@ITEM@@\n"
if TEXTO:find(SEPARADOR, 1, true) then
  local lista, pos = {}, 1
  while true do
    local a, b = TEXTO:find(SEPARADOR, pos, true)
    local pedaco = TEXTO:sub(pos, a and a - 1 or #TEXTO)
    local ok, r = pcall(avaliar, pedaco)
    lista[#lista+1] = ok and r or { erro = "calculo" }
    if not a then break end
    pos = b + 1
  end
  return dkjson.encode({ varios = lista })
end
return dkjson.encode(avaliar(TEXTO))
