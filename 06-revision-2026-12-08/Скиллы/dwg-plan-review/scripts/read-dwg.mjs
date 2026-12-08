import { readFile, writeFile } from 'node:fs/promises';
import { join, resolve } from 'node:path';
import { pathToFileURL } from 'node:url';

const [input, output, packageDir] = process.argv.slice(2);
if (!input || !output || !packageDir) {
  throw new Error('Usage: node read-dwg.mjs <input.dwg> <new-output.json> <libredwg-package>');
}
const libRoot = resolve(packageDir);
const packageInfo = JSON.parse(await readFile(join(libRoot, 'package.json'), 'utf8'));
const entry = packageInfo.exports?.['.']?.import ?? packageInfo.module ?? packageInfo.main;
const { Dwg_File_Type, LibreDwg } = await import(pathToFileURL(join(libRoot, entry)));
const parser = await LibreDwg.create(join(libRoot, 'wasm') + '/');
const bytes = await readFile(input);
const pointer = parser.dwg_read_data(bytes, Dwg_File_Type.DWG);
if (!pointer) throw new Error('LibreDWG could not open the drawing.');
const drawing = parser.convert(pointer);
if (!drawing.entities?.length) throw new Error('No drawing entities were decoded.');
const dimensions = drawing.entities
  .filter(entity => entity.type === 'DIMENSION')
  .map(({ layer, text, measurement, subDefinitionPoint1, subDefinitionPoint2 }) =>
    ({ layer, text, measurement, subDefinitionPoint1, subDefinitionPoint2 }));
const summary = { version: bytes.toString('ascii', 0, 6), units: drawing.header?.insUnits ?? drawing.header?.INSUNITS,
  entityCount: drawing.entities.length, dimensions };
const document = { summary, drawing };
await writeFile(output, JSON.stringify(document, (_, value) => typeof value === 'bigint' ? value.toString() : value, 2),
  { flag: 'wx' });
console.log(JSON.stringify({ ...summary, dimensions: dimensions.length }));
