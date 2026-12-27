// Derive overlaps independently from the packaged parcel and grid tables.
// A missing grid cannot silently turn a real-candidate check into a fixture pass.
import assert from 'node:assert/strict'
import {readFileSync} from 'node:fs'
import {join} from 'node:path'

export function retainedGrids(root) {
  const read = path => JSON.parse(readFileSync(join(root,path),'utf8'))
  const meta = read('data/manifest.json')
  const gaps = read('data/estimates/index.json')
  const overlaps = []
  for (const state of meta.states_available) {
    const parcels = new Map(read('data/zip/'+state+'.json').map(r => [r.zcta,r]))
    for (const grid of read('data/estimates/zip/'+state+'.json')) {
      const zip = grid.zcta, id = state+'/'+zip
      const parcel = parcels.get(zip)
      assert.equal(grid.state,state,id)
      assert.equal(grid.parcel_records,parcel?.records ?? 0,id)
      if (!grid.parcel_records) {
        assert.equal(gaps[state][zip],grid.estimate_status,id)
        continue
      }
      assert.ok(!Object.hasOwn(gaps[state],zip),'Retained grid in gap index '+id)
      const profile = read('regions/'+state+'/'+zip.slice(0,3)+'.json')[zip]
      for (const [basis,title] of [['parcels','Residential parcels'],['grid','Grid estimate']]) {
        const card = profile.split('<article>').find(html => html.startsWith('<h2>'+title+'</h2>'))
        assert.ok(card?.split('</article>')[0].includes('href="/?basis='+basis+'#'+id+'"'),basis+' link '+id)
      }
      overlaps.push({parcel,grid})
    }
  }
  assert.equal(overlaps.length,meta.estimates.retained_overlap_state_zip_areas ?? 0,
    'Retained grid total differs from manifest')
  console.log('PASS',overlaps.length,'retained grid profiles and separate parcel/grid links')
  return overlaps
}
