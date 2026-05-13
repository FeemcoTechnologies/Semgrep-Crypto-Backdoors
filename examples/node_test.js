const crypto = require("crypto");
const key = crypto.createSecretKey(Buffer.from("aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"));

function dump() {
  const v8 = require("v8");
  console.log(v8.getHeapSnapshot());
}

function debug(req, res) {
  const plaintext = decrypt(req.body.data, key);
  res.send(plaintext); // debug bypass
}
