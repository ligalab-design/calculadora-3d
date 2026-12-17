# Carimbo Personalizado LIGA LAB — 3 peças

Modelado no **Blender 4.0** (`carimbo_liga_lab.blend`), gerado por `blender/build_stamp.py`:
`blender -b -P blender/build_stamp.py -- --render`. As medidas ficam no topo do script.

## Medidas
- Base: 150 × 90 mm, que também é a área de impressão.
- Altura da base: 50 mm. Altura total: 95 mm.
- Desenho da matriz: monograma de 55 × 52 mm e "LIGA LAB." com 132 × 17 mm. Relevo de 2,0 mm, já espelhado.

## Peças
| # | Arquivo | Material / cor | Encaixe |
|---|---|---|---|
| 1 | `1_pegador.stl` | PLA/PETG rosa | Encaixa no pino em "D" do corpo, que não deixa girar. Tem 3 nervuras de pressão. Uma gota de cola é opcional. |
| 2 | `2_corpo.stl` | PLA/PETG creme | Peça única: base, anel e pino em cima, e o rebaixo da matriz embaixo. |
| 3 | `3_matriz_TPU.stl` | TPU rosa (95A) | **Encaixe por pressão no rebaixo do corpo.** O degrau do dorso trava atrás de uma aba de 0,6 mm. Para trocar, puxe pelos entalhes das pontas. |

## Impressão (Bambu Lab P2S), sem suportes
- Os STL já estão na posição de impressão.
- **Corpo:** deitado sobre a traseira, já exportado assim. Use 3–4 paredes e preenchimento gyroid de 10–15 %.
- **Pegador:** em pé, com a base na mesa. Use 4 paredes e 20 % de preenchimento.
- **Matriz em TPU:** com o desenho para cima. Use 100 % de preenchimento (ou 3 paredes e 40 %) e velocidade baixa.
