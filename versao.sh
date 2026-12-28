#!/bin/sh
# rode depois de mudar o site.js: troca a versão no index.html para o navegador não usar o arquivo antigo
v=$(sha256sum site.js | cut -c1-8); sed -i "s/site\.js?v=[0-9a-f]*/site.js?v=$v/" index.html
