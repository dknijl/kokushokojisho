import {test,expect} from './support';
test('public v1 CORS covers preflight, bad input, missing route and throttling',async({request})=>{
 const headers={Origin:'https://outside.example','Content-Type':'application/json'};
 const preflight=await request.fetch('/api/v1/rpc/lookup_word',{method:'OPTIONS',headers:{...headers,'Access-Control-Request-Method':'POST','Access-Control-Request-Headers':'content-type'}});
 expect(preflight.status()).toBe(204);expect(preflight.headers()['access-control-allow-origin']).toBe('*');expect(preflight.headers()['access-control-allow-credentials']).toBeUndefined();
 const invalid=await request.post('/api/v1/rpc/lookup_word',{headers,data:{q:''}});expect(invalid.status()).toBe(400);expect(invalid.headers()['access-control-allow-origin']).toBe('*');
 const missing=await request.get('/api/v1/rpc/nonexistent',{headers});expect(missing.status()).toBe(404);expect(missing.headers()['access-control-allow-origin']).toBe('*');
 const calls=await Promise.all(Array.from({length:30},()=>request.post('/api/v1/rpc/lookup_text',{headers,data:{q:'UNREGISTERED'}})));
 const throttled=calls.find(response=>response.status()===429);expect(throttled).toBeTruthy();expect(throttled!.headers()['access-control-allow-origin']).toBe('*');expect(throttled!.headers()['retry-after']).toBe('1');
});
