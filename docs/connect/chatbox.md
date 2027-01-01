---
pageClass: uses-address
---

# Chatbox

[Chatbox](https://chatboxai.app) is a chat app for computers and phones that lets you use your own models.

1. [Create an API key](./api-key.md) that can use **General chat**. To pick models in Chatbox, also tick them under **Models it can call by name**.
2. In Chatbox, open **Settings**, then **Model Provider**, and click **Add**.
3. Name it `Switchyard` and choose **OpenAI API compatible**.
4. Fill in:

   | Field | Enter |
   |---|---|
   | API Host | `http://localhost:8000` |
   | API Key | The key you copied |
   | API path | Leave it empty |

5. Add a model named `chat`, or the exact name of one you ticked.
6. Save, then click **Check**.

If the address above starts with `localhost`, it works only on this computer. From another one, use the server's own address.

## Good to know

- **Use the installed app.** The web version cannot connect, because Switchyard does not accept requests from other websites.
- **Text only.** Sending a picture gives an error. Use [Image to text](../use/image-to-text.md) for those.
- **Chats stay in Chatbox.** They do not appear in Switchyard.

These steps follow Chatbox's own guide. Names may differ a little between versions.
