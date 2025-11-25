// simple image preview
const fileInputs = document.querySelectorAll('input[type=file]');
fileInputs.forEach(fi => {
  fi.addEventListener('change', (e)=>{
    const file = e.target.files[0];
    if(!file) return;
    const p = document.createElement('p'); 
    p.textContent = `Selected: ${file.name}`;
    e.target.parentNode.appendChild(p);
  })
})
