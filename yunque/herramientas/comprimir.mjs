// Paso 7: comprime los GLB con cuantización + meshopt (three.js los lee con MeshoptDecoder).
//   npm i @gltf-transform/core @gltf-transform/extensions @gltf-transform/functions meshoptimizer
//   node comprimir.mjs entrada.glb salida.glb
import { NodeIO, PropertyType } from '@gltf-transform/core';
import { ALL_EXTENSIONS } from '@gltf-transform/extensions';
import { weld, dedup, prune, meshopt, resample } from '@gltf-transform/functions';
import { MeshoptDecoder, MeshoptEncoder } from 'meshoptimizer';
import fs from 'node:fs';
const [, , ent, sal] = process.argv;
await MeshoptEncoder.ready; await MeshoptDecoder.ready;
const io = new NodeIO().registerExtensions(ALL_EXTENSIONS).registerDependencies({ 'meshopt.encoder': MeshoptEncoder, 'meshopt.decoder': MeshoptDecoder });
const doc = await io.read(ent);
await doc.transform(dedup({ propertyTypes: [PropertyType.ACCESSOR, PropertyType.TEXTURE] }),   // sin fusionar materiales: su nombre elige el sombreador
  weld(), resample({ tolerance: 1e-4 }), prune({ keepAttributes: true, keepLeaves: true }),
  meshopt({ encoder: MeshoptEncoder, level: 'medium', quantizePosition: 15, quantizeNormal: 10, quantizeTexcoord: 14, quantizeColor: 8, quantizeWeight: 8 }));
await io.write(sal, doc);
console.log(sal.split('/').pop(), (fs.statSync(ent).size / 1024 | 0) + ' KB -> ' + (fs.statSync(sal).size / 1024 | 0) + ' KB');
