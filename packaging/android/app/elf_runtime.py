"""Read target ELF dynamic symbols without executing the library."""
import struct

MISSING_SYMBOL='_ZNSt6__ndk113__hash_memoryEPKvm'

def elf_interface(data):
 def span(offset,length):
  if offset<0 or length<0 or offset+length>len(data):raise ValueError('Truncated ELF')
  return data[offset:offset+length]
 if len(data)<64 or data[:6]!=b'\x7fELF\x02\x01' or struct.unpack_from('<H',data,18)[0]!=183:
  raise ValueError('Expected ELF64 little-endian AArch64')
 offset=struct.unpack_from('<Q',data,40)[0];size,count=struct.unpack_from('<HH',data,58)
 if size<64 or not count:raise ValueError('Missing ELF sections')
 span(offset,size*count)
 rows=[struct.unpack_from('<IIQQQQIIQQ',data,offset+i*size) for i in range(count)]
 defined=set();undefined=set()
 for row in rows:
  if row[1]!=11:continue
  if row[6]>=len(rows) or row[9]<24 or row[5]%row[9]:raise ValueError('Invalid dynamic symbol table')
  names=rows[row[6]];strings=span(names[4],names[5]);span(row[4],row[5])
  for offset in range(row[4],row[4]+row[5],row[9]):
   name,info,other,index,value,length=struct.unpack_from('<IBBHQQ',data,offset)
   end=strings.find(b'\0',name)
   if end<name:raise ValueError('Invalid ELF symbol name')
   symbol=strings[name:end].decode()
   if index and info>>4 in {1,2} and other&3 in {0,3}:defined.add(symbol)
   elif not index and info>>4==1:undefined.add(symbol)
 return defined,undefined

def check_cpp_interfaces(libraries,runtime):
 if runtime not in libraries:raise ValueError('C++ runtime missing')
 if MISSING_SYMBOL not in libraries[runtime][0]:raise ValueError('C++ runtime lacks '+MISSING_SYMBOL)
 providers=set().union(*(value[0] for value in libraries.values()))
 missing={name:sorted(symbol for symbol in value[1] if ('__ndk1' in symbol or '__cxxabiv1' in symbol) and symbol not in providers) for name,value in libraries.items()}
 missing={name:symbols for name,symbols in missing.items() if symbols}
 if missing:raise ValueError('Unresolved C++ imports: '+str(missing))
 return sum(len(value[1]) for value in libraries.values())
