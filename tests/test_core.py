import io
import json
import unittest

from redirect_hop_check.cli import main


def hop(url='http://a.example/x', status=200, location=None, method='GET', headers=None, body=None):
    return {'request': {'method': method, 'url': url, 'headers': headers or [], 'body': body},
            'response': {'status': status, 'location': [] if location is None else location}}


def run(hops=None, args=None, raw=None, opener=None):
    out, err = io.StringIO(), io.StringIO()
    if raw is None:
        raw = json.dumps({'hops': hops if hops is not None else [hop()]}).encode()
    files = {'a.json': raw}
    code = main(['prog'] + (args if args is not None else ['a.json']), out, err,
                opener if opener is not None else files.__getitem__)
    return code, out.getvalue(), err.getvalue()


def error(code):
    return (2, '', 'unreadable: ' + code + '\n')


def line(code, hop_number=1, detail='-'):
    return (1, 'hop %d %s %s\n' % (hop_number, code, detail), '')


class CoreTests(unittest.TestCase):
    def test_stderr_argv_no_tokens(self): self.assertEqual(run(args=[]), error('argv'))
    def test_stderr_argv_unknown_flag(self): self.assertEqual(run(args=['--unknown']), error('argv'))
    def test_stderr_argv_limit_equals(self): self.assertEqual(run(args=['--limit=5', 'a.json']), error('argv'))
    def test_stderr_argv_second_limit(self): self.assertEqual(run(args=['--limit', '5', '--limit', '10', 'a.json']), error('argv'))
    def test_stderr_argv_json_not_slot_1(self): self.assertEqual(run(args=['a.json', '--json']), error('argv'))
    def test_stderr_argv_json_twice(self): self.assertEqual(run(args=['--json', '--json', 'a.json']), error('argv'))
    def test_stderr_argv_extra_file(self): self.assertEqual(run(args=['a.json', 'b.json']), error('argv'))
    def test_stderr_limit_missing(self): self.assertEqual(run(args=['--limit']), error('limit'))
    def test_stderr_limit_arabic(self): self.assertEqual(run(args=['--limit', '٥', 'a.json']), error('limit'))
    def test_stderr_limit_zero_pad(self): self.assertEqual(run(args=['--limit', '05', 'a.json']), error('limit'))
    def test_stderr_limit_plus(self): self.assertEqual(run(args=['--limit', '+5', 'a.json']), error('limit'))
    def test_stderr_limit_minus(self): self.assertEqual(run(args=['--limit', '-1', 'a.json']), error('limit'))
    def test_stderr_limit_decimal(self): self.assertEqual(run(args=['--limit', '5.0', 'a.json']), error('limit'))
    def test_stderr_limit_consumes_json(self): self.assertEqual(run(args=['--limit', '--json', 'a.json']), error('limit'))
    def test_stderr_sensitive_missing(self): self.assertEqual(run(args=['--sensitive-header']), error('sensitive-token'))
    def test_stderr_sensitive_bad(self): self.assertEqual(run(args=['--sensitive-header', 'bad name', 'a.json']), error('sensitive-token'))
    def test_sensitive_json_name_exit_0(self): self.assertEqual(run(args=['--sensitive-header', '--json', 'a.json']), (0, '', ''))
    def test_sensitive_caret_and_pipe_stored(self): self.assertEqual(run(args=['--sensitive-header', '^|', 'a.json']), (0, '', ''))
    def test_stderr_io(self):
        def bad(path): raise OSError()
        self.assertEqual(run(opener=bad), error('io'))
    def test_stderr_recursion(self):
        def bad(path): raise RecursionError()
        self.assertEqual(run(opener=bad), error('recursion'))
    def test_stderr_too_large(self): self.assertEqual(run(raw=('é' * 40000).encode()), error('too-large'))
    def test_stderr_nul(self): self.assertEqual(run(raw=b'\0\xff'), error('nul'))
    def test_stderr_utf8_byte(self): self.assertEqual(run(raw=b'\xff'), error('utf8'))
    def test_stderr_utf8_surrogate_location(self): self.assertEqual(run([hop(status=302, location=['\ud800'])]), error('utf8'))
    def test_stderr_utf8_surrogate_700(self): self.assertEqual(run([hop(status=302, location=['\ud800' * 700])]), error('utf8'))
    def test_stderr_utf8_kept_then_surrogate(self): self.assertEqual(run(raw=b'{"a":"x","a":"\\uD800"}'), error('utf8'))
    def test_stderr_utf8_surrogate_then_plain(self): self.assertEqual(run(raw=b'{"a":"\\uD800","a":"x"}'), error('utf8'))
    def test_stderr_utf8_discarded_object(self): self.assertEqual(run(raw=b'{"a":1,"a":{"b":"\\uD800"}}'), error('utf8'))
    def test_stderr_utf8_discarded_inner_dup(self): self.assertEqual(run(raw=b'{"a":1,"a":{"b":"ok","b":"\\uD800"}}'), error('utf8'))
    def test_stderr_utf8_discarded_list(self): self.assertEqual(run(raw=b'{"a":1,"a":[{"b":"\\uD800"}]}'), error('utf8'))
    def test_stderr_utf8_top_array(self): self.assertEqual(run(raw=b'["\\uD800"]'), error('utf8'))
    def test_stderr_dup_key_plain(self): self.assertEqual(run(raw=b'{"a":1,"a":2}'), error('dup-key'))
    def test_stderr_dup_key_float(self): self.assertEqual(run(raw=b'{"a":1,"a":1.5}'), error('dup-key'))
    def test_stderr_too_deep_nine(self): self.assertEqual(run(raw=b'['*9+b'1'+b']'*9), error('too-deep'))
    def test_stderr_depth_eight_not_too_deep(self): self.assertEqual(run(raw=b'['*8+b'1'+b']'*8), error('json'))
    def test_stderr_too_deep_close_then_open(self): self.assertEqual(run(raw=b'}'+b'['*9+b'1'+b']'*9), error('too-deep'))
    def test_stderr_json_truncated_dup(self): self.assertEqual(run(raw=b'[{"a":1,"a":2},'), error('json'))
    def test_stderr_json_float(self): self.assertEqual(run(raw=b'{"a":301.0}'), error('json'))
    def test_stderr_json_nan(self): self.assertEqual(run(raw=b'{"a":NaN}'), error('json'))
    def test_stderr_json_infinity(self): self.assertEqual(run(raw=b'{"a":Infinity}'), error('json'))
    def test_stderr_json_long_int(self): self.assertEqual(run(raw=b'{"a":'+b'1'*5000+b'}'), error('json'))
    def test_stderr_json_not_object(self): self.assertEqual(run(raw=b'[]'), error('json'))
    def test_stderr_status_negative_20_digits(self): self.assertEqual(run([hop(status=-10000000000000000000)]), error('status'))
    def test_stderr_status_twenty_digits_not_http(self): self.assertEqual(run([hop(status=10000000000000000000)]), error('status'))
    def test_stderr_file_key_extra_top(self): self.assertEqual(run(raw=b'{"hops":[],"extra":1}'), error('file-key'))
    def test_stderr_file_key_extra_request(self):
        h = hop(); h['request']['extra'] = 1
        self.assertEqual(run([h]), error('file-key'))
    def test_stderr_hop_count(self): self.assertEqual(run([]), error('hop-count'))
    def test_stderr_method(self): self.assertEqual(run([hop(method='INVALID')]), error('method'))
    def test_stderr_method_on_unread_limit_hop(self): self.assertEqual(run([hop(status=302, location=['/y']), hop(url='http://a.example/y', method='INVALID')], args=['--limit','1','a.json']), error('method'))
    def test_stderr_url_uppercase_scheme(self): self.assertEqual(run([hop(url='HTTP://a.example/x')]), error('url'))
    def test_stderr_url_before_headers_shape(self): self.assertEqual(run([hop(url='ftp://a.example/', headers='flat')]), error('url'))
    def test_url_brackets_exit_0(self): self.assertEqual(run([hop(url='http://a.example/x?a[0]=1')]), (0,'',''))
    def test_url_bad_host_exit_0(self): self.assertEqual(run([hop(url='http://bad_host/z')]), (0,'',''))
    def test_url_ipv6_ok(self): self.assertEqual(run([hop(url='http://[::1]/')]), (0,'',''))
    def test_url_ipv6_one_group_rejected(self):
        self.assertEqual(run([hop(url='http://[1]/')]), error('url'))
        self.assertEqual(run([hop(url='http://' + '1' * 5000 + '.1.1.1/')]), error('url'))
    def test_stderr_headers_shape_flat_mix(self): self.assertEqual(run([hop(headers=[['','v'],'flat'])]), error('headers-shape'))
    def test_stderr_headers_shape_object(self): self.assertEqual(run([hop(headers={'x':'v'})]), error('headers-shape'))
    def test_stderr_header_name_empty(self): self.assertEqual(run([hop(headers=[['','v']])]), error('header-name'))
    def test_stderr_header_value_control(self): self.assertEqual(run([hop(headers=[['x','\n']])]), error('header-value'))
    def test_stderr_body(self): self.assertEqual(run([hop(body={'content_type':''})]), error('body'))
    def test_stderr_status(self): self.assertEqual(run([hop(status=99)]), error('status'))
    def test_stderr_location_type(self): self.assertEqual(run([hop(location=['x', 1])]), error('location-type'))
    def test_location_missing(self): self.assertEqual(run([hop(status=302)]), line('location-missing'))
    def test_location_count(self): self.assertEqual(run([hop(status=302, location=['a','b'])]), line('location-count'))
    def test_location_empty(self): self.assertEqual(run([hop(status=302, location=[''])]), line('location-empty'))
    def test_location_long_eacute_1500(self): self.assertEqual(run([hop(status=302, location=['é'*1500])]), line('location-long'))
    def test_location_long_2049(self): self.assertEqual(run([hop(status=302, location=['x'*2049])]), line('location-long'))
    def test_location_2048_kept_then_chain_short(self): self.assertEqual(run([hop(status=302, location=['x'*2048])]), line('chain-short'))
    def test_location_char(self): self.assertEqual(run([hop(status=302, location=['é'])]), line('location-char'))
    def test_location_escape(self): self.assertEqual(run([hop(status=302, location=['%z'])]), line('location-escape'))
    def test_location_comma(self): self.assertEqual(run([hop(status=302, location=['/a,b'])]), line('location-comma'))
    def test_location_userinfo_empty_local(self): self.assertEqual(run([hop(status=302, location=['http://' + chr(64) + 'a.example/z'])]), line('location-userinfo'))
    def test_location_scheme_bc(self): self.assertEqual(run([hop(status=302, location=['b:c'])]), line('location-scheme'))
    def test_location_scheme_https_z(self): self.assertEqual(run([hop(status=302, location=['https:z'])]), line('location-scheme'))
    def test_location_scheme_http_z_note(self): self.assertEqual(run([hop(status=302, location=['http:z'])]), (1,'hop 1 location-scheme -\nnote hop 1 lenient-differs http://a.example/z\n',''))
    def test_location_scheme_empty_authority_no_note(self): self.assertEqual(run([hop(status=302, location=['http:///z'])]), line('location-scheme'))
    def note_case(self, value): self.assertEqual(run([hop(status=302, location=[value])]), (1,'hop 1 location-scheme -\nnote hop 1 lenient-differs '+value+'\n',''))
    def test_location_scheme_port_080_note(self): self.note_case('http://a.example:080/z')
    def test_location_scheme_empty_port_note(self): self.note_case('http://a.example:/z')
    def test_location_scheme_port_65536_note(self): self.note_case('http://a.example:65536/z')
    def test_location_scheme_port_abc_note(self): self.note_case('http://a.example:abc/z')
    def test_location_scheme_underscore_only_note(self): self.note_case('http://_/z')
    def test_localhost_is_reg_name(self): self.assertEqual(run([hop(status=302, location=['http://localhost/z'])]), line('chain-short'))
    def test_location_unexpected_only(self): self.assertEqual(run([hop(location=['/z']),hop()]), line('location-unexpected'))
    def test_chain_after_stop_only(self): self.assertEqual(run([hop(), hop()]), line('chain-after-stop',2))
    def test_unread_invalid_method_is_chain_after_stop(self): self.assertEqual(run([hop(), hop(method='INVALID')]), line('chain-after-stop',2))
    def test_chain_short_one_hop(self): self.assertEqual(run([hop(status=302, location=['/z'])]), line('chain-short'))
    def test_chain_short_bad_host_no_note(self): self.assertEqual(run([hop(status=302, location=['http://BAD_HOST:80/z'])]), line('chain-short'))
    def test_bad_host_two_hop_clean(self): self.assertEqual(run([hop(status=302, location=['http://BAD_HOST:80/z']),hop(url='http://bad_host/z')]), (0,'',''))
    def test_target_mismatch(self): self.assertEqual(run([hop(status=302, location=['/z']),hop(url='http://a.example/y')]), line('target-mismatch',2))
    def check_target(self, base, location, target): self.assertEqual(run([hop(url=base,status=302,location=[location]),hop(url=target)]), (0,'',''))
    def test_strict_table(self):
        base='http://a.example/x/y?q=1#frag'
        for loc, target in [('/z','http://a.example/z#frag'),('z','http://a.example/x/z#frag'),('../z','http://a.example/z#frag'),('//b.example/z','http://b.example/z#frag'),('?r=2','http://a.example/x/y?r=2#frag'),('./b:c','http://a.example/x/b:c#frag')]:
            with self.subTest(loc=loc): self.check_target(base,loc,target)
        self.assertEqual(run([hop(url=base, status=302, location=['#n']), hop(url='http://a.example/x/y?q=1#n')]), line('loop', 2, 'http://a.example/x/y?q=1'))
    def test_fragment_people(self): self.check_target('http://a.example/~tim','/People.html#tim','http://a.example/People.html#tim')
    def test_fragment_larry(self): self.check_target('http://a.example/index.html#larry','http://b.example/index.html','http://b.example/index.html#larry')
    def test_empty_fragment_keeps_hash(self): self.check_target('http://a.example/x#frag','/z#','http://a.example/z#')
    def test_rel_1_2_and_a_b(self):
        for loc in ('1:2','a_b:c'): self.check_target('http://a.example/x/y',loc,'http://a.example/x/'+loc)
    def test_base_dotdot_then_z(self): self.check_target('http://a.example/a/b/..','z','http://a.example/a/z')
    def test_query_question(self): self.check_target('http://a.example/x','?','http://a.example/x?')
    def test_host_lower_b_example(self): self.check_target('http://a.example/x','http://B.EXAMPLE/z','http://b.example/z')
    def test_method_table(self):
        for status,current,nxt,expected in [(301,'POST','GET',None),(302,'POST','HEAD','method-not-allowed'),(301,'POST','PUT','method-changed'),(302,'PUT','GET','method-changed'),(303,'POST','PUT','method-not-allowed'),(307,'POST','GET','method-changed'),(308,'POST','POST',None)]:
            with self.subTest(status=status,current=current,nxt=nxt):
                result=run([hop(status=status,location=['/z'],method=current),hop(url='http://a.example/z',method=nxt)])
                self.assertEqual(result, line(expected,2,nxt) if expected else (0,'',''))
    def test_body_on_retrieval_and_content_header(self):
        result=run([hop(method='POST',status=303,location=['/z']),hop(url='http://a.example/z',body={'content_type':'text/plain'},headers=[['Content-Type','v']])])
        self.assertEqual(result,(1,'hop 2 body-on-retrieval -\nhop 2 content-header content-type\n',''))
    def test_skip_cross_origin_and_downgrade(self):
        result=run([hop(url='https://a.example/x',method='POST',status=303,location=['http://b.example/z']),hop(url='http://b.example/z',body={'content_type':'text/plain'},headers=[['Content-Type','v'],['Cookie','v']])])
        self.assertEqual(result,(1,'hop 2 body-on-retrieval -\nhop 2 body-cross-origin -\nhop 2 downgrade -\nhop 2 content-header content-type\nhop 2 header-forbid cookie\n',''))
    def test_skip_host_mismatch(self): self.assertEqual(run([hop(method='POST',status=303,location=['/z']),hop(url='http://a.example/z',headers=[['Host','b.example'],['Content-Type','v']])]), (1,'hop 2 host-mismatch host\nhop 2 content-header content-type\n',''))
    def test_content_header_same_get_silent(self): self.assertEqual(run([hop(status=302,location=['/z']),hop(url='http://a.example/z',headers=[['Content-Type','v']])]), (0,'',''))
    def test_cross_origin_body_is_exit_0(self): self.assertEqual(run([hop(method='POST',status=307,location=['http://b.example/z']),hop(url='http://b.example/z',method='POST',body={'content_type':'text/plain'})]),line('body-cross-origin',2))
    def loop_hops(self): return [hop(url='http://a.example/1',status=302,location=['/1']),hop(url='http://a.example/1')]
    def limit_hops(self): return [hop(url='http://a.example/1',status=302,location=['/2']),hop(url='http://a.example/2',status=302,location=['/3'])]
    def test_loop_only_line(self): self.assertEqual(run(self.loop_hops()), line('loop',2,'http://a.example/1'))
    def test_hop_limit_1_only_line(self): self.assertEqual(run(self.limit_hops(),args=['--limit','1','a.json']), line('hop-limit',2,'1'))
    def test_hop_limit_default_stops_on_21(self): self.assertEqual(run([hop(url='http://a.example/'+str(i),status=302,location=['/'+str(i+1)]) for i in range(21)]), line('hop-limit',21,'20'))
    def test_json_exit_0(self): self.assertEqual(run(args=['--json','a.json']), (0,'{"findings":[],"notes":[]}\n',''))
    def test_json_loop_object(self): self.assertEqual(run(self.loop_hops(),args=['--json','a.json']), (1,'{"findings":[{"hop":2,"code":"loop","detail":"http://a.example/1","header_index":0}],"notes":[]}\n',''))
    def test_json_hop_limit_object(self): self.assertEqual(run(self.limit_hops(),args=['--json','--limit','1','a.json']), (1,'{"findings":[{"hop":2,"code":"hop-limit","detail":"1","header_index":0}],"notes":[]}\n',''))
    def test_json_lenient_note_object(self): self.assertEqual(run([hop(url='http://a.example/x/y?q=1#frag',status=302,location=['http:z'])],args=['--json','a.json']), (1,'{"findings":[{"hop":1,"code":"location-scheme","detail":"-","header_index":0}],"notes":[{"hop":1,"lenient":"http://a.example/x/z#frag"}]}\n',''))
    def test_marker_absent(self):
        result=run([hop(method='POST',status=303,location=['/z']),hop(url='http://a.example/z',headers=[['X-Name','MARKERVALUE'],['Content-Type','v']])])
        self.assertEqual(result,line('content-header',2,'content-type'))
    def test_opener_skipped_on_argv(self):
        def bad(path): raise AssertionError('opened')
        self.assertEqual(run(args=['--unknown'],opener=bad),error('argv'))
