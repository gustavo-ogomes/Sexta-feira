# Spotify

## Sem configuração (funciona já)
"Coloque Highway to Hell" → o assistente abre o app do Spotify na busca `spotify:search:highway to hell`.
Ele **não** consegue iniciar a faixa sozinho nesse modo (limitação honesta — não há API oficial sem login).

## Com a Web API (tocar automaticamente) — exige Spotify Premium
1. Acesse developer.spotify.com/dashboard → *Create app* (gratuito; o dono do app precisa ser Premium desde 2026).
2. Redirect URI: `http://127.0.0.1:8765/callback` · APIs: *Web API*.
3. Copie o **Client ID** (não há segredo: usamos PKCE) para `config/user.toml`:
   ```toml
   [spotify]
   client_id = "SEU_CLIENT_ID"
   ```
4. Diga/digite "conecte o Spotify" (ferramenta `spotify_connect`) e autorize no navegador.
   O token fica em `data/spotify_token.json` (fora do Git).
5. "Coloque Highway to Hell" → busca a faixa e toca no dispositivo ativo; se nenhum estiver ativo, abre o app
   e tenta de novo.

Nada é comprado ou assinado automaticamente. Escopos usados: leitura/controle de reprodução.
