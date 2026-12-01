# Provador de Cabelo FiveM

Aplicativo local para pegar um cabelo gerado no **Meshy** (`.glb`), encaixar na cabeça do
`mp_f_freemode_01`, definir o balanço e exportar.

A interface abre no navegador. Quem faz o processamento é o **Blender do seu PC**, rodando
escondido. Não precisa instalar mais nada.

## Como abrir (Windows)

1. Baixe esta pasta (`provador-cabelo`) para o seu PC.
2. Dê dois cliques em **`iniciar.bat`**.
   - Se ele não achar o Blender, crie um arquivo `blender.txt` nesta pasta com o caminho do
     `blender.exe`. Exemplo: `C:\Program Files\Blender Foundation\Blender 4.2\blender.exe`
3. O navegador abre em `http://localhost:8765`. Na primeira vez, ele pede o caminho do seu
   `Provador_FiveM.blend`, de onde tira a cabeça e o corpo do ped.
4. Deixe a janela preta aberta enquanto usa o aplicativo. Para encerrar, é só fechá-la.

## Como usar

| Passo | Onde |
|---|---|
| Abrir um cabelo | **Arquivo → Abrir modelo** ou arrastar o `.glb` para a tela |
| Ajustar o encaixe | Painel **Encaixe**, ou as ferramentas Mover (M), Escalar (S) e Girar (R) |
| Ver o que balança | **P**, ou a caixa "Ver o que balança". Azul fica preso, vermelho balança |
| Testar o movimento | **B**, ou "▶ Testar movimento", com Nenhum / Pouco / Médio / Bastante |
| Exportar | Painel **Exportação** → Exportar (Ctrl+E) |
| Gerar direto no Meshy | **Arquivo → Gerar com Meshy** (precisa da chave da API em Configurações) |

Vistas: **1** frente, **2** trás, **3** lado, **4** 3/4.

## O que o aplicativo faz sozinho

1. **Reduz** o modelo do Meshy para cerca de 150 mil triângulos. Ele vira só um *molde* da forma.
2. **Encaixa** o molde na cabeça do ped, ajustando escala e posição.
3. **Reconstrói o cabelo** com fios contínuos. Ele lê do molde para onde o cabelo corre, faz os
   fios crescerem a partir do couro cabeludo do ped e contorna os ombros, caindo na frente ou
   atrás. É o que impede o cabelo de ficar "quebrado", porque o Meshy entrega milhares de lascas
   soltas, e não fios.
4. **Gera hair cards** (tiras com textura de fios) e uma **touca** por baixo, que esconde o couro
   cabeludo. A textura sai em tons de cinza e aceita todas as cores da paleta do jogo.
5. **Calcula o balanço:** o que fica perto da cabeça fica preso, e as pontas ficam soltas. Isso é
   salvo no grupo de vértices `balanco`.
6. **Exporta** `.blend`, `.fbx`, `.glb` e a textura `_fios.png` para `exportados/<nome>/`.

Painel **Penteado**: Comprimento, Mechas no ombro (frente/trás/auto), Ondas e Volume. Depois é só
clicar em **Reconstruir** (leva uns 10 segundos).
Painel **Cor da prévia**: muda a cor só na tela, para ver como fica no jogo.

## Ainda não faz (próxima etapa)

- **Cloth do GTA:** gerar a malha de cloth com as cápsulas e exportar `.ydd`/`.yld` pelo
  Sollumz. A prévia de balanço é só uma simulação no navegador.
- **Ondas e volume copiados do molde:** hoje são controles manuais, e não são lidos do Meshy.

## Arquivos

```
iniciar.bat / iniciar.sh   abre o servidor dentro do Blender
servidor/servidor.py       servidor local + fila de tarefas
servidor/pipeline.py       importar, reduzir, encaixar, mapa do corpo
servidor/reconstruir.py    lê o molde e faz os fios crescerem
servidor/cards.py          hair cards, textura de fios, touca
web/                       interface (three.js)
dados/        (local)      ped extraído do seu .blend + arquivos de trabalho
exportados/   (local)      resultados
config.json   (local)      caminho do Provador e chave do Meshy
```

`dados/`, `exportados/` e `config.json` ficam só no seu PC e não vão para o GitHub.
