function checkBackend(){

    const resultDiv = document.getElementById("result")
    const url = "http://localhost:5000/health"
    const data = fetch(url)
        .then(res => {
            console.log(res)
            return res.json()
        })
        .then(data => {
           resultDiv.textContent = data.status
        })


}