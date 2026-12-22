// Cifra los datos de la beta con la contraseña del secreto BETA_PASSWORD (AES-GCM, clave PBKDF2).
// Uso: node tools/cifrar.js <datos en claro> <beta/datos.js>. Si nada ha cambiado, no toca el archivo.
const fs = require("fs"), c = require("crypto");
const [, , entrada, salida] = process.argv;
const N = 600000;
const norm = s => s.normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase().trim().replace(/[\s-]+/g, "-");
const clave = norm(process.env.BETA_PASSWORD || "");
if (!clave) { console.error("ERROR: falta el secreto BETA_PASSWORD (Settings → Secrets and variables → Actions). No se ha cambiado nada."); process.exit(1); }
const { cabecera, datos } = JSON.parse(fs.readFileSync(entrada, "utf8"));
const texto = JSON.stringify(datos);
let sal = c.randomBytes(16);
let k = null;
try {
  const v = JSON.parse(fs.readFileSync(salida, "utf8").match(/const CIFRADO = (\{.*\});/)[1]);
  const b = s => Buffer.from(s, "base64"), C = b(v.c), k0 = c.pbkdf2Sync(clave, b(v.s), v.n, 32, "sha256");
  const d = c.createDecipheriv("aes-256-gcm", k0, b(v.i));
  d.setAuthTag(C.subarray(-16));
  const antes = Buffer.concat([d.update(C.subarray(0, -16)), d.final()]).toString("utf8");
  if (antes === texto) { console.log("Datos cifrados: sin cambios"); process.exit(0); }
  sal = b(v.s); k = k0; // misma contraseña: quien ya entró no tiene que repetirla
} catch (_) { /* primera vez, o contraseña nueva */ }
k = k || c.pbkdf2Sync(clave, sal, N, 32, "sha256");
const iv = c.randomBytes(12), e = c.createCipheriv("aes-256-gcm", k, iv);
const C = Buffer.concat([e.update(texto, "utf8"), e.final(), e.getAuthTag()]);
const v = { s: sal.toString("base64"), i: iv.toString("base64"), n: N, c: C.toString("base64") };
fs.writeFileSync(salida, cabecera + "const CIFRADO = " + JSON.stringify(v) + ";\n");
console.log("Datos cifrados");
