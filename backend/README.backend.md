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
song: `{type:"song", songId, isKids}` — `songId` número (ex: 23 + `isKids:false` => A23), código (ex: "C3") ou `null` para cântico em branco (`customTitle` + `paragraphs[]`).
reading: `{type:"reading", reference}` — ex: "Rm 8:28-30"; o texto dos versículos é inserido a seguir.
title: `{type:"title", title, subtitle?}` — slide de secção.
text: `{type:"text", title?, body}` — slide de texto (ex: orações, ofertório).
supper: `{type:"supper", notes?}` — copia o slide da Ceia do template nessa posição; a Ceia só acontece se o bloco existir.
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
    {"type": "song", "songId": 23, "isKids": false},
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

