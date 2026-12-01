# Site de apresentação do TCC C18

Abra `index.html` no navegador. O método, os resultados das três trilhas e a discussão integrada estão reunidos em uma página estática. Os arquivos do site usam caminhos relativos, inclusive em um endereço como `usuario.github.io/nome-do-repositorio/`.

## Publicação no GitHub Pages

1. **No repositório do grupo.** Uma pessoa com permissão de administração ou manutenção pode configurar a origem em **Settings → Pages**. Uma opção é usar uma branch de publicação, por exemplo `gh-pages`, com o conteúdo de `project-site/` na raiz. Em **Build and deployment**, selecionar **Deploy from a branch**, a branch de publicação e a pasta `/(root)`. Se o grupo já tiver uma origem de publicação, combinar com quem a mantém onde incorporar o site.
2. **Em um repositório próprio.** Criar um repositório dedicado ao site e copiar o conteúdo de `project-site/` para a raiz. Em **Settings → Pages**, selecionar **Deploy from a branch**, a branch `main` e a pasta `/(root)`. Depois da primeira implantação, usar o endereço exibido pelo GitHub na própria seção **Pages**.

Em ambos os casos, a raiz publicada contém `index.html`, `.nojekyll` e as pastas `assets/` e `materials/`. O link “Código e dados no GitHub” aponta para o repositório do grupo mesmo quando o site é hospedado em outro local.

[Documentação do GitHub sobre a origem de publicação](https://docs.github.com/en/pages/getting-started-with-github-pages/configuring-a-publishing-source-for-your-github-pages-site)

## Fontes dos resultados

- Os valores e protocolos seguem os capítulos 3 e 5 da versão local da monografia e os materiais de apresentação.
- O banner e o press release estão em `materials/`. A seção Materiais do site pode receber o link da monografia assim que houver um PDF final ou um endereço público do grupo.
- O gráfico de dispersão na seção de mutação corresponde à figura `mutacao/economia-retencao.pdf` da monografia.
