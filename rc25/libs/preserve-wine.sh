#!/bin/bash
set -eu
test "$#" -eq 2 || exit 2
exec /usr/bin/env -i PATH=/usr/bin:/bin LC_ALL=C /usr/bin/perl - "$1" "$2" <<'PERL'
use strict;
use warnings FATAL => 'all';
use Digest::SHA;
use Fcntl qw(:DEFAULT :mode);
use File::Basename qw(dirname);
use File::Temp;
use Errno qw(ENOENT);

my ($src, $dst) = @ARGV;
my $alias = 'lib/libMoltenVK.dylib';
my $target = 'libnvk_wine.dylib';
my (%sha, %mode, %bytes, %dirs);
$dirs{'.'} = 1;
while (<DATA>) {
    chomp;
    my ($hash, $perm, $size, $name) = split / /;
    die "Invalid Wine manifest\n" unless $hash =~ /^[0-9a-f]{64}$/ && $perm =~ /^0(644|755)$/
        && $size =~ /^\d+$/ && $name =~ m{^[A-Za-z0-9_.-][A-Za-z0-9_./-]*$}
        && $name !~ m{(^|/)\.\.(/|$)} && !exists $sha{$name};
    $sha{$name} = $hash;
    $mode{$name} = oct $perm;
    $bytes{$name} = $size;
    for (my $d = dirname($name); $d ne '.'; $d = dirname($d)) { $dirs{$d} = 1 }
}
die "Incomplete Wine manifest\n" unless keys(%sha) == 29 && keys(%dirs) == 10;

sub absent {
    return 0 if lstat($_[0]);
    die "Cannot inspect Wine path\n" unless $! == ENOENT;
    return 1;
}
sub trusted_dir {
    my @s = lstat($_[0]);
    die "Unsafe Wine directory\n" unless @s && S_ISDIR($s[2]) && $s[4] == $> && !($s[2] & 0022);
}
sub audit {
    my ($base) = @_;
    my %want = (%dirs, %sha, $alias => 1);
    delete $want{'.'};
    for my $d (sort keys %dirs) {
        my $dir = $d eq '.' ? $base : "$base/$d";
        trusted_dir($dir);
        opendir my $dh, $dir or die "Cannot enumerate Wine files\n";
        while (defined(my $f = readdir $dh)) {
            next if $f eq '.' || $f eq '..';
            my $name = $d eq '.' ? $f : "$d/$f";
            die "Unknown Wine content, preserving original only\n" unless delete $want{$name};
        }
        closedir $dh or die "Cannot finish Wine listing\n";
    }
    die "Missing Wine files\n" if keys %want;
    die "Unexpected Wine symlink\n" unless -l "$base/$alias" && readlink("$base/$alias") eq $target;
    for my $name (sort keys %sha) {
        my $path = "$base/$name";
        my @s = lstat($path);
        die "Unexpected Wine file $name\n" unless @s && S_ISREG($s[2]) && $s[3] == 1 && $s[4] == $>
            && !($s[2] & 07022) && $s[7] == $bytes{$name};
        sysopen my $in, $path, O_RDONLY | O_NOFOLLOW | O_NONBLOCK or die "Cannot read $name\n";
        my @opened = stat($in);
        die "Wine input changed\n" unless $opened[0] == $s[0] && $opened[1] == $s[1];
        die "Wine checksum failed $name\n" unless Digest::SHA->new(256)->addfile($in)->hexdigest eq $sha{$name};
        close $in or die "Read failed\n";
    }
}
die "Invalid Wine staging paths\n" unless $src =~ m{^/} && $dst =~ m{^/} && index("$dst/", "$src/") != 0;
die "Wine destination already exists\n" unless absent($dst);
trusted_dir(dirname($dst));
exit 0 if absent($src);
trusted_dir(dirname($src));
audit($src);
umask 0022;
my $stage = File::Temp->newdir("$dst.work.XXXXXXXX");
for my $d (sort keys %dirs) {
    next if $d eq '.';
    mkdir "$stage/$d", 0755 or die "Wine staging mkdir failed\n";
}
for my $name (sort keys %sha) {
    sysopen my $in, "$src/$name", O_RDONLY | O_NOFOLLOW | O_NONBLOCK or die "Wine read failed\n";
    sysopen my $out, "$stage/$name", O_WRONLY | O_CREAT | O_EXCL, $mode{$name} or die "Wine write failed\n";
    my $left = $bytes{$name};
    while ($left > 0) {
        my $n = read $in, my $buf, 262144;
        die "Wine input changed\n" unless $n && $n <= $left;
        print {$out} $buf or die "Wine copy failed\n";
        $left -= $n;
    }
    close $in or die "Wine read failed\n";
    close $out or die "Wine write failed\n";
}
symlink $target, "$stage/$alias" or die "Wine alias failed\n";
audit("$stage");
chmod 0755, "$stage" or die "Wine staging mode failed\n";
rename "$stage", $dst or die "Wine staging rename failed\n";
print "Wine provider verified and preserved\n";
__DATA__
205f939d9c15120bbbb2de29172ebf2cb19de8978f3acd7883514fecf7d99f59 0644 4530 BUILD.json
6341bf0563cd49c44e15cc5abab15fe21ce31bc4718bb353330b650141025213 0644 1396 DLSS-BUILD.json
6bbd6623d78f8279557da106a9a0d1a6f72847334d71c91f2463b2a5ef11348b 0644 1692 DXVK-BUILD.json
31918a470a88b434ea9a3849cf7cc533cdaff87a651d9e171629a017e255e2a7 0644 5774 FRONTEND-BUILD.json
0f2092e013b5d234835ad2ac04e382fe67eca8810424ba157d527280e062f02c 0644 1094 LICENSES/DXVK-NVAPI-MIT.txt
a5cb1a6ded7d2d7e92d550ba28edd21be2d1d4044662b399887351023e30ce64 0644 1074 LICENSES/DXVK-zlib.txt
0d1a0472ecc81830e75c20d59b0ea02841e3db21255e0ebad97ab682c54d6615 0644 1816 LICENSES/Mesa-license.rst
c692fb14ad4f499c6aee1b9e144e6905148c420e6225b17cb2937366c1e507ad 0644 22653 LICENSES/NVIDIA-NGX-driver-license.txt
e237fa56668030e928551ddd60f05df5fe957f75eab874bbd017e085ed722e7c 0644 26434 LICENSES/Wine-LGPL-2.1.txt
1b5c7a92697863d38fd2779af76732acfb8f521b758781eab057ad966701b0b7 0644 4647 LICENSES/frontend-PolyForm-Noncommercial-1.0.0.txt
825ecce7c240aa4824cd80f27640cba19c74f7187b1ecdf8c1a2645ddb4d30c3 0644 498 LICENSES/vkd3d-proton-AUTHORS.txt
f51ad4bf5a3bd2b5f383fe28150b23d01e6f5d7b620b194150e7c6a620c43c1f 0644 800 LICENSES/vkd3d-proton-COPYING.txt
dc626520dcd53a22f727af3ee42c770e56c97a64fe3adb063799d8ab032fe551 0644 26530 LICENSES/vkd3d-proton-LICENSE.txt
0401b24b9023bd8cf39d5a86772cd4bb8a3372b7a7644791f3adc2e52933ec27 0644 20592 README.md
db1876a5434014bd064e7b24f05ab7962c11a4e7137d2ffc85b940829d0f7916 0644 2514 SHA256SUMS
16deff48072da125437c63ac8556397fe1c13a1e948dcaf29b718c833244e2db 0644 3734 VKD3D-BUILD.json
b3eba6f667fa8771d18b38436ee3632fcdcf168fa631963fec84756a55470b27 0755 95104 bin/nvk-runtime
bdad96fdca36050a94a221bb89eab4fc5db6e53ef799494a68957a2e2b28e283 0755 1992304 dlss/x64/_nvngx.dll
1bcf9b68a53f35d94e9e7dfdb68244d74c6300f3979906009478c320a780e12e 0755 2093070 dlss/x64/nvapi64.dll
52a68acc4e477eeff598b5ca01f26215dc5aa487c8f150b02c27ad099c11de0b 0755 478976 dlss/x64/nvngx.dll
0fdb761e2888762820e4ad7cc1ff1df440d7b39c421002d13e8bdfe47f27a977 0644 405 dxvk/source-changes.patch
8e8430c96fe9e0bf27b3cf579115b4f8239c856d57e6e668a934d783467a58f8 0644 8290304 dxvk/x64/d3d11.dll
b0123f58a0edd9bb1dfde2f768ef77b06d22acd614a56511864c7e1ae7b4fa94 0644 5640192 dxvk/x64/dxgi.dll
bf337eb1c310348514dc4111e9999feed8ae93951fd91ec001547d7928739843 0755 20251152 lib/libnvk_renderer.dylib
606594b3785137e9bbacc131b886f4d5927ea5f900b09f4894cb8d065ea03446 0755 188992 lib/libnvk_wine.dylib
23aaa4391ba6afcef707353dbd316c674fab45029f688c88781163034266b90f 0644 4825 nvk-wine-runtime.json
281ceddcb5f9cc0644f0d020c3ecf4a5bd9837ed5a23277fa4087fb62f0e11af 0644 2333 vkd3d/source-changes.patch
813569f4371d2bcefeb15503df2986909035f6cc787a7e3b8315d461e0edcef9 0755 491520 vkd3d/x64/d3d12.dll
e4ed1d342cc3b5c7cfad3bff7103a9befed5bf580b6b54b37823fd4f78d434d7 0755 6524928 vkd3d/x64/d3d12core.dll
PERL
