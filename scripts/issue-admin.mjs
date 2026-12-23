// Generate a separate random password for each person. Never accept a chosen password.
import {randomBytes, createHash} from 'node:crypto'
const user=process.argv[2]
if(!/^[a-z0-9_-]{3,40}$/.test(user||'')) throw Error('Use a lowercase username (3 to 40 characters).')
const password=randomBytes(32).toString('base64url')
const verifier=createHash('sha256').update(user+':'+password).digest('hex')
console.log('Give this user their password privately:',password)
console.log('Merge this record into the ADMIN_USERS secret:',JSON.stringify({[user]:verifier}))
