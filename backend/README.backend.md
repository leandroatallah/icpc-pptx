                             # Cenario
Pretendo que implementes uma solução em Python para gerar automaticamente uma apresentação PowerPoint (.pptx) a partir de:
- Um Template T (PowerPoint base).
- Um Catálogo M (PowerPoint com repositório de cânticos).
O resultado deve ser um ficheiro PPTX válido, não corrompido, preservando integralmente layouts, masters, temas, fundos, imagens, tipos de letra, tamanhos, cores, posicionamentos e restantes elementos visuais dos slides originais.

# Ficheiros
Template: ICPC_Culto_Dominical_Template.pptx
Catálogo: ICPC_Canticos.pptx

# Requisitos funcionais
Precisas de suportar:

## Operação 1
Substituição de placeholders no Template T
Exemplo:
- "<$week>" -> "14"
- "<$music1_num>" -> "1"
- "<$music1_title>" -> "Alegrai-nos no Senhor"

## Operação 2
Remover slides específicos do Template T
Exemplo:
- Remover slide 5
- Remover slide 8

## Operação 3
Inserir slides do catálogo M numa posição específica
Exemplo:
Inserir slides:
- M[10]
- M[11]
Após T[3]

Preservando:
- fundo
- fontes
- tamanhos
- estilos
- imagens
- tabelas
- gráficos
- layouts
- masters
- temas
- posicionamento
Ou seja, um verdadeiro "deep copy".

# Bibliotecas usadas:
- python-pptx (para operação 1 e 2)
- pptx-slide-copier (para operação 3)

# Arquitetura

├── engine/ (pasta para orquestração)
│
├── operations (pasta para as operações)
│
├── model/ (pasta para modelos)
│
├── data/
│ ├── ICPC_Canticos.pptx
│ └── ICPC_Culto_Dominical_Template.pptx
│
└── main.py (rotina principal)

# Dados de Entrada
JSON canónico com a seguinte estrutura (`shared/schema.json`):
title: texto livre do culto (preenche a capa; o nome do .pptx deriva do título).
program: lista ordenada de blocos, cada um com `type`:
song: `{type:"song", songId, customTitle?, paragraphs?}` — `songId` código (ex: "A23", "C3") ou número (ex: 23 => A23) ou `null` para cântico em branco (`customTitle` + `paragraphs[]`). Não há mais distinção entre cântico adulto e infantil.
reading: `{type:"reading", reference}` — ex: "Rm 8:28-30"; renderiza só a referência, como bloco de texto com subtítulo "LEITURA ALTERNADA" (sem texto bíblico, por enquanto).
text: `{type:"text", subtitle?, title?, body}` — bloco único de texto (subtítulo + título + texto); usa o slide 2 do template (chaves `<$subtitle>`/`<$title>`/`<$text>`, centralizado), sempre 1 slide; shapes de campos vazios são removidas; título com mais de uma linha desloca título+subtítulo para cima para não cobrir o texto (como no arquivo da semana 18).
supper: `{type:"supper", notes?}` — renderiza 1 slide pelo slide de texto do template, com título fixo "Celebração da Ceia do Senhor" (o template não tem mais slide próprio de Ceia); `notes` vira o corpo, a não ser que repita o título. A Ceia só acontece se o bloco existir.
Exemplo:
{
"files": {
  "template": "data/ICPC_Culto_Dominical_Template.pptx",
  "songs": "data/ICPC_Canticos.pptx",
  "bible": "data/acf.json"
},
"data": {
  "title": "18º Domingo após o Pentecoste",
  "program": [
    {"type": "song", "songId": 23},
    {"type": "reading", "reference": "Rm 8:28-30"},
    {"type": "supper", "notes": "Celebração da Ceia"}
  ]
}
}

# Construção automática do índice
O sistema nunca deve usar listas hardcoded.
Deve construir automaticamente um índice do catálogo percorrendo todos os slides e identificando padrões:
CÂNTICO Axx
CÂNTICO Cxx

A partir desse índice deve determinar automaticamente:
- código da música
- título
- slide inicial
- slide final
- lista completa de slides pertencentes ao cântico

# Inserção de slides
Os slides dos cânticos devem ser copiados do catálogo para o documento final preservando:
- Slide Master
- Layout
- Theme
- Background
- Images
- Shapes
- Tables
- Charts
- Fontes
- Cores
- Animações suportadas
- Posicionamento

O efeito pretendido é equivalente a um deep copy completo do slide.

