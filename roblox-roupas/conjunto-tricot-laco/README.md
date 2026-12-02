# Conjunto de tricô com laço (Roblox, Layered Clothing)

Top tomara-que-caia canelado com laço branco + cardigã aberto de manga sino, feito a partir da imagem de referência.

![Frente, costas e 3/4](previews/folha_conjunto.jpg)

![Detalhe e braços abaixados](previews/folha_detalhe_e_bracos_abaixados.jpg)

## O que tem aqui

| Pasta | Peça | Triângulos | Tipo sugerido no Studio |
| --- | --- | --- | --- |
| `ConjuntoTricotLaco/` | Top + laço + cardigã numa peça só | 3.520 | Jacket (ou Sweater) |
| `TopTricotLaco/` | Só o top com o laço | 812 | TShirt (ou Shirt) |
| `CardigaTricotSino/` | Só o cardigã | 2.708 | Jacket |

As duas peças separadas podem ser vestidas juntas no avatar (o cardigã por cima do top) e publicadas como itens diferentes.

Cada pasta contém:

- `Nome.fbx`: arquivo para importar no Roblox Studio (malha + esqueleto R15 + `_InnerCage` + `_OuterCage` + texturas embutidas).
- `Nome.blend`: o mesmo modelo no Blender, para editar.
- `Nome_ALB.png` (cor bege), `Nome_ALB_taupe.png` e `Nome_ALB_cinza.png` (cores alternativas), `Nome_NOR.png` (normal, formato OpenGL), `Nome_RGH.png` (rugosidade) e `Nome_MET.png` (metal), todas 1024×1024.

## Como colocar no Roblox Studio

1. Na aba **Home**, clique em **Import** e escolha o `.fbx`. Depois clique em **Import**.
2. Na aba **Avatar**, clique em **Accessory** para abrir o Accessory Fitting Tool.
3. No campo **Part**, selecione o `MeshPart` da roupa no Explorer e clique em **Next**.
4. Em **Asset Type**, escolha **Clothing** e o tipo da tabela acima. Clique em **Next**.
5. Teste em corpos e animações diferentes e clique em **Generate MeshPart Accessory**.

Para trocar a cor, abra o `SurfaceAppearance` dentro do `MeshPart` e troque o **ColorMap** por uma das texturas `_ALB_taupe` ou `_ALB_cinza`.

Se as texturas não aparecerem depois da importação, envie os PNG pelo Asset Manager e ligue no `SurfaceAppearance`: `_ALB` em ColorMap, `_NOR` em NormalMap, `_RGH` em RoughnessMap, `_MET` em MetalnessMap.

## O que foi conferido e o que não foi

Conferido aqui, reimportando cada FBX no Blender:

- até 4.000 triângulos, malha única, UVs dentro de 0–1, no máximo 3 ossos por vértice;
- esqueleto e cage interna idênticos ao molde oficial do Roblox, cages com a mesma contagem de vértices e os mesmos UVs;
- nenhum vértice da roupa dentro da cage interna;
- nomes `Nome_InnerCage` e `Nome_OuterCage` corretos.

Não conferido: a importação e o encaixe dentro do Roblox Studio, que não roda neste ambiente. O ajuste fino no avatar precisa ser visto no Accessory Fitting Tool.

Pontos de atenção:

- A boca da manga sino e as tiras que pendem abaixo da cintura ficam de propósito fora da cage externa, como a documentação do Roblox orienta para partes salientes. Se o Studio reclamar da cage, é nessa região que se ajusta.
- Com os braços abaixados, a manga larga atravessa a lateral do quadril. É o esperado para esse tipo de manga.
- As mangas cobrem as mãos, como na referência.

## Gerar de novo

Os modelos são gerados por script (`fonte/build.py`, Blender 5.3 como módulo Python `bpy`, mais `numpy` e `pillow`). O molde é o `LCL_Shirt_LongSleeve_Flannel_001.fbx`, do pacote [Additional-FBX-assets.zip](https://prod.docsiteassets.roblox.com/assets/accessories/reference-files/Additional-FBX-assets.zip) da documentação do Roblox.

```bash
python fonte/build.py -- molde.fbx saida/set set ConjuntoTricotLaco
python fonte/build.py -- molde.fbx saida/top top TopTricotLaco
python fonte/build.py -- molde.fbx saida/cardigan cardigan CardigaTricotSino
python fonte/render.py -- saida/set/ConjuntoTricotLaco.blend saida/previas front,back,q a 1000
python fonte/validate.py -- molde.fbx saida/set/ConjuntoTricotLaco.fbx
```

Medidas, cores e comprimentos (altura do top, largura da manga, tamanho do laço, cor do tricô) são constantes no começo de cada seção do `build.py`.
