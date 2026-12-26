
const chat = document.getElementById("chat");
const query = document.getElementById("userQuery");

function send() {

    const text = query.value.trim();

    if (text === "") return;

   
    const userDiv = document.createElement("div");
    userDiv.className = "msg_user";

    const userx = document.createElement("p");
    userx.textContent = text;

    userDiv.appendChild(userx);
    chat.appendChild(userDiv);

    
    const botDiv = document.createElement("div");
    botDiv.className = "msg_bot";

    const botx = document.createElement("p");
    botx.textContent = "...";

    botDiv.appendChild(botx);
    chat.appendChild(botDiv);

    
    chat.scrollTop = chat.scrollHeight;

    
    query.value = "";
}
