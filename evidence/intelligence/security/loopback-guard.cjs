const net = require('node:net');
const dns = require('node:dns');
const dgram = require('node:dgram');
const { syncBuiltinESMExports } = require('node:module');

const allowedPort = Number(process.env.ARTOKUN_SNAPSHOT_PORT);
if (!Number.isInteger(allowedPort) || allowedPort < 1024 || allowedPort > 65535) {
  throw new Error('Invalid snapshot TCP port');
}

function denied() {
  const error = new Error('Network operation denied by Artokun snapshot guard');
  error.code = 'ERR_ARTOKUN_NETWORK_DENIED';
  throw error;
}

const connect = net.Socket.prototype.connect;
Object.defineProperty(net.Socket.prototype, 'connect', { value: function (...args) {
  const supplied = Array.isArray(args[0]) ? args[0] : args;
  const first = supplied[0];
  const options = typeof first === 'number' ? { port: first, host: supplied[1] } : first;
  if (!options || typeof options !== 'object' || options.path != null || options.fd != null ||
      Number(options.port) !== allowedPort || options.host !== '127.0.0.1') denied();
  return connect.apply(this, args);
}});
Object.defineProperty(net.Server.prototype, 'listen', { value: denied });
dgram.createSocket = denied;
for (const api of [dns, dns.promises, dns.Resolver.prototype, dns.promises.Resolver.prototype]) {
  for (const key of Object.getOwnPropertyNames(api)) {
    if (/^(lookup|resolve|reverse)/.test(key) && typeof api[key] === 'function') api[key] = denied;
  }
}
syncBuiltinESMExports();
