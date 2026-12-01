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

1. **Reduz** o modelo do Meshy. Um modelo de 5 milhões de triângulos vira 150 mil na prévia e o
   número que você escolher na exportação.
2. **Encaixa** o cabelo na cabeça do ped, ajustando escala e posição para a parte de dentro
   ficar a cerca de 4 mm do couro cabeludo.
3. **Empurra** para fora qualquer parte que atravesse a pele.
4. **Calcula o balanço:** quanto mais longe da cabeça, mais solto. Isso fica salvo no grupo de
   vértices `balanco`.
5. **Exporta** `.blend`, `.fbx` e `.glb`, com as texturas, para `exportados/<nome>/`. O cabelo
   sai com o grupo `SKEL_Head` e, se a opção "Tingível" estiver marcada, com a textura em tons
   de cinza para aceitar a paleta de cor do jogo.

## Ainda não faz (próxima etapa)

- **Cloth do GTA:** gerar a malha de cloth com as cápsulas e exportar `.ydd`/`.yld` pelo
  Sollumz. A prévia de balanço é só uma simulação no navegador. No jogo, o movimento depende
  do cloth.
- **Hair cards:** hoje a redução de polígonos só simplifica a malha do Meshy, e abaixo de cerca
  de 30 mil triângulos as mechas começam a parecer picotadas.

## Arquivos

```
iniciar.bat / iniciar.sh   abre o servidor dentro do Blender
servidor/servidor.py       servidor local + fila de tarefas
servidor/pipeline.py       importar, reduzir, encaixar, balanço, exportar
web/                       interface (three.js)
dados/        (local)      ped extraído do seu .blend + arquivos de trabalho
exportados/   (local)      resultados
config.json   (local)      caminho do Provador e chave do Meshy
```

`dados/`, `exportados/` e `config.json` ficam só no seu PC e não vão para o GitHub.
