# Guia de campo em PDF (prospecção em Goiânia, sábado 5/12/2026)

O repositório guarda só o código. Dados, fotos, mapas e o PDF ficam fora dele, porque têm nomes e endereços de comércios e o repositório é público.

## Gerar
Tudo roda numa pasta de trabalho fora do repositório:

    bash tools/guia-pdf/scripts/coleta.sh <pasta_de_trabalho>                 # tudo, ~45 min
    bash tools/guia-pdf/scripts/coleta.sh <pasta_de_trabalho> textos pdf      # só refazer textos e PDF

As etapas, a ordem e os hosts que a rede precisa liberar estão no cabeçalho de `scripts/coleta.sh`:
listas, detalhes, stats, osm, cnpj, selecao, rota, fotos, casar, textos, clima e pdf.

Saída:
- `<pasta>/pdf/out/guia.pdf`
- prévias em `<pasta>/pdf/out/prev/p-NN.png`

Se algum conteúdo passar da margem, `render.mjs` avisa com "ATENÇÃO, conteúdo fora da página" e o número da página.

Ajustes de foto ficam em listas opcionais na pasta de dados, fora do repositório porque têm nomes de comércios. Cada linha é um trecho do nome.
- `pdf/data/prefere_fachada.txt`: usar a fachada do Street View no lugar da foto principal, quando ela mostra rostos ou só um produto.
- `pdf/data/sem_foto.txt`: usar as iniciais quando não há foto boa nem fachada.

## O que o guia tem (37 páginas na versão de 4/12/2026)
- **Abertura**: capa, o plano do dia e o roteiro hora a hora com a previsão do tempo (Open-Meteo) e o plano para chuva.
- **Os dois bairros**:
  - por que estes dois bairros
  - o ranking dos 50 melhores de cada bairro, com a nota decomposta
- **Contexto e venda**: a 44, oferta e preço, abordagem, objeções e ângulos por segmento.
- **Três seções de rota**, cada uma com mapa, itinerário, fichas na ordem da rota, reservas e o "Controle do bloco":
  - Manhã no Parque Atheneu (8h)
  - Fim da manhã no Pedro Ludovico
  - Almoço, tarde e noite no Parque Atheneu
- **Fechamento**: depois do sábado, e método, fontes e limites.

## Mapa do código
- `selecionar.py`: escolhe os 50 alvos de cada área (15 A e 35 B).
  - Entram negócios independentes, com 20 ou mais avaliações, que abrem no sábado.
  - A nota soma três partes: clientela, lacunas no Google e segmento.
- `rota.py`: monta os blocos do dia e a rota a pé pelas ruas do OpenStreetMap (`ruas.py`).
  - Cada lugar vai para o último bloco em que ainda está aberto.
  - Conta 7 min por A, 4 min por B e 4,5 km/h a pé.
- `textos.py`: escreve os motivos e a abordagem de cada ficha.
  - O segmento vem da categoria do Google.
  - Em "Restaurante" genérico, o horário de sábado decide entre a abordagem de almoço e a de pedido da tarde ou da noite.
- `build.py`: monta as fichas A, B e mini e o HTML de medição, e faz a paginação.
- `paginas.py`: monta as páginas do guia. Roda dentro de `build.py`.
- `graficos.py` e `mapas.py`: gráficos e mapas em SVG.
- `render.mjs`: mede as fichas e gera o PDF com o Chromium do Playwright.

Regras de paginação:
- Fichas A com no máximo 85 mm, para caberem três por página.
- As reservas preenchem a página.
- Na última página de cada seção, a sobra recebe o "Controle do bloco"; se a tabela não couber, recebe linhas de anotação.

## Limites conhecidos
- 10 das 47 paradas não mostram horário no Google. A rota supõe de 8h às 17h30, ou das 18h em diante para lanche da noite.
- A previsão do tempo muda. Vale gerar de novo com `coleta.sh <pasta> clima pdf` na véspera.
- O funil de conversão é hipótese: não há dado bom de prospecção presencial no Brasil.
- No gráfico de densidade da página 04, o número de Campinas (155) vem da primeira coleta, de 3/12, e não desta. Está marcado com asterisco no gráfico.
