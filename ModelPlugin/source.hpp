#pragma once
#include "input.hpp"
#include <zlib.h>
namespace hio4::workshop {
// Read only the fixed metadata names requested by the registry. No extraction.
class Source {
    fs::path root;
    struct Entry { unsigned method,compressed,size,offset,crc; };
    std::map<string,Entry> index;
    string prefix="hoi4/";
    std::ifstream archive;
    size_t budget=32u<<20;
    static unsigned u16(string_view b,size_t i){
        return (unsigned char)b.at(i) | unsigned((unsigned char)b.at(i+1))<<8;
    }
    static unsigned u32(string_view b,size_t i){return u16(b,i) | u16(b,i+2)<<16;}
    string bytes(uint64_t at,size_t n){
        string b(n,0);
        require(bool(archive.seekg(at).read(b.data(),n)),"truncated ZIP");
        return b;
    }
    void scan(){
        archive.open(root,std::ios::binary);
        auto length=fs::file_size(root);
        auto start=length>65557?length-65557:0;
        auto tail=bytes(start,length-start);
        auto end=tail.rfind("PK\x05\x06");
        require(end!=string::npos && end+22<=tail.size() && end+22+u16(tail,end+20)==tail.size()
                && !u32(tail,end+4) && u16(tail,end+8)==u16(tail,end+10),"invalid ZIP directory");
        auto count=u16(tail,end+10),size=u32(tail,end+12),offset=u32(tail,end+16);
        require(count<65535 && size<=16u<<20 && uint64_t(offset)+size<=start+end,"unsupported ZIP directory");
        auto central=bytes(offset,size);
        decltype(index) legacy;
        size_t pos=0;
        for(unsigned i=0;i<count;++i){
            require(pos+46<=size && u32(central,pos)==0x02014b50,"invalid ZIP entry");
            auto n=u16(central,pos+28);
            auto next=pos+46+n+u16(central,pos+30)+u16(central,pos+32);
            require(next<=size,"truncated ZIP name");
            auto key=central.substr(pos+46,n);
            if((key.starts_with(prefix) || key.starts_with("hio4/")) && key.find('/',5)==string::npos && n>5){
                Entry e{u16(central,pos+10),u32(central,pos+20),u32(central,pos+24),
                        u32(central,pos+42),u32(central,pos+16)};
                auto& entries=key.starts_with(prefix)?index:legacy;
                require(!(u16(central,pos+8)&1) && entries.emplace(key.substr(5),e).second,"invalid ZIP metadata");
            }
            pos=next;
        }
        // Select one complete namespace. Never supplement a new work with stale files.
        if(index.empty()){
            prefix="hio4/";
            index.swap(legacy);
        }
    }
    string unpack(const string& key){
        auto e=index.at(key);
        require(e.compressed<=5u<<20 && e.size<=4u<<20 && e.size<=budget,"oversized ZIP metadata");
        auto h=bytes(e.offset,30);
        require(u32(h,0)==0x04034b50 && u16(h,8)==e.method && !(u16(h,6)&1),"invalid ZIP header");
        auto pos=uint64_t(e.offset)+30;
        require(bytes(pos,u16(h,26))==prefix+key,"mismatched ZIP name");
        auto data=bytes(pos+u16(h,26)+u16(h,28),e.compressed);
        if(e.method==8){
            string out(e.size+1,0);
            z_stream z{};
            z.next_in=reinterpret_cast<Bytef*>(data.data());z.avail_in=e.compressed;
            z.next_out=reinterpret_cast<Bytef*>(out.data());z.avail_out=e.size+1;
            require(inflateInit2(&z,-MAX_WBITS)==Z_OK,"ZIP inflater");
            int result=inflate(&z,Z_FINISH);
            inflateEnd(&z);
            require(result==Z_STREAM_END && z.total_in==e.compressed && z.total_out==e.size,"invalid deflate data");
            out.resize(e.size);
            data.swap(out);
        }else require(!e.method,"unsupported ZIP compression");
        require(data.size()==e.size && crc32(0,reinterpret_cast<const Bytef*>(data.data()),e.size)==e.crc,"ZIP CRC mismatch");
        return data;
    }
public:
    explicit Source(const fs::path& path):root(path){
        if(fs::is_regular_file(path))scan();
        else root/=(fs::exists(path/"hoi4")?"hoi4":"hio4");
    }
    bool has(const string& key)const{
        return archive.is_open()?index.contains(key):fs::is_regular_file(root/key);
    }
    string load(const string& key){
        auto b=archive.is_open()?unpack(key):read(root/key);
        require(b.size()<=budget && b.find('\0')==string::npos,"invalid profile size");
        budget-=b.size();
        if(b.starts_with("\xef\xbb\xbf"))b.erase(0,3);
        std::erase(b,'\r');
        return b;
    }
};
}
