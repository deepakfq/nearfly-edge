// Shows readings as they come, on this computer or from a paired one. Run `nearfly-edge run` first.
import { NearFlyEdge } from '@nearfly/edge';

const edge = await NearFlyEdge.connect();
console.log('Waiting for readings');
for await (const r of edge.watch()) console.log(r.stream, r.value, r.from ? `from ${r.from}` : 'from this computer');
