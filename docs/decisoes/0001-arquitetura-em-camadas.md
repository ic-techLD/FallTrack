# 0001. Arquitetura em camadas com domínio puro

**Contexto.** O código anterior misturava cálculo, previsão, montagem de gráficos e textos de interface em uma única função (`analyze`), com dicionários sem tipo e estado global. Isso dificultava testes e qualquer troca de infraestrutura.

**Decisão.** Separar domínio (física pura), aplicação (casos de uso e portas), infraestrutura (OpenCV, ffmpeg, disco, SQLite, processos) e apresentação (FastAPI e React). A composição acontece só em `bootstrap.py`. As portas são `typing.Protocol`, sem herança obrigatória.

**Consequências.** O domínio pode ser testado com dados sintéticos sem OpenCV. Trocar o armazenamento ou a fila não toca nos casos de uso. Há mais arquivos do que antes, mas cada um tem uma responsabilidade.
