#include <sys/mman.h>
#include <fcntl.h>
struct ArcsOnDisk {
 Arc *data=nullptr;size_t count=0,capacity=0;
 void reserve(size_t n){
  capacity=n;
  char name[]="nat/tmp/adj-XXXXXX";
  int fd=mkstemp(name);if(fd<0)throw runtime_error("scratch file");unlink(name);
  if(ftruncate(fd,n*sizeof(Arc)))throw runtime_error("scratch size");
  data=(Arc*)mmap(nullptr,n*sizeof(Arc),PROT_READ|PROT_WRITE,MAP_SHARED,fd,0);close(fd);
  if(data==MAP_FAILED)throw runtime_error("scratch map");
  madvise(data,n*sizeof(Arc),MADV_SEQUENTIAL);
 }
 void push_back(Arc a){if(count==capacity)throw runtime_error("too many edges");data[count++]=a;}
 size_t size()const{return count;}
 Arc&operator[](size_t i){return data[i];}
 Arc*begin(){return data;}
 Arc*end(){return data+count;}
 ~ArcsOnDisk(){munmap(data,capacity*sizeof(Arc));}
};
